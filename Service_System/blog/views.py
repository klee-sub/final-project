import re

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max
from django.http import FileResponse, HttpResponse
from django.shortcuts import render, get_object_or_404
import os
from datetime import timedelta

import requests
from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import Device, Edge, Post, Recording, Session
from .serializers import EdgeSerializer, PostSerializer, RecordingSerializer, SessionSerializer

@login_required
def post_list(request):
    edges = Edge.objects.filter(owner=request.user)
    posts = Post.objects.filter(edge__owner=request.user).select_related('edge').order_by('-created_date')
    if request.GET.get('edge'):
        posts = posts.filter(edge_id=request.GET['edge'])
    if request.GET.get('label'):
        posts = posts.filter(title__icontains=request.GET['label'])
    return render(request, 'blog/post_list.html', {'posts': posts, 'edges': edges})

@login_required
def post_detail(request, pk):
    post = get_object_or_404(Post.objects.select_related('edge'), pk=pk, edge__owner=request.user)
    if not post.read:
        post.read = True
        post.save(update_fields=['read'])
    recording = post.edge.recordings.filter(started__lte=post.created_date, ended__gte=post.created_date).first()
    offset = max(0, int((post.created_date - recording.started).total_seconds()) - 10) if recording else 0
    return render(request, 'blog/post_detail.html', {'post': post, 'recording': recording, 'offset': offset})

@login_required
def edge_list(request):
    edges = Edge.objects.filter(owner=request.user).annotate(alerts=Count('posts'), last_alert=Max('posts__created_date'))
    return render(request, 'blog/edge_list.html', {'edges': edges})

@login_required
def edge_live(request, pk):
    edge = get_object_or_404(Edge, pk=pk, owner=request.user)
    return render(request, 'blog/edge_live.html', {'edge': edge})

@login_required
def recording_list(request):
    edges = Edge.objects.filter(owner=request.user)
    recordings = Recording.objects.filter(edge__owner=request.user).select_related('edge').order_by('-started')
    if request.GET.get('edge'):
        recordings = recordings.filter(edge_id=request.GET['edge'])
    if request.GET.get('date'):
        recordings = recordings.filter(started__date=request.GET['date'])
    return render(request, 'blog/recording_list.html', {'recordings': recordings, 'edges': edges})

@login_required
def recording_detail(request, pk):
    recording = get_object_or_404(Recording.objects.select_related('edge'), pk=pk, edge__owner=request.user)
    alerts = recording.edge.posts.filter(created_date__range=(recording.started, recording.ended)).order_by('created_date')
    for alert in alerts:
        alert.offset = int((alert.created_date - recording.started).total_seconds())
    return render(request, 'blog/recording_detail.html', {'recording': recording, 'alerts': alerts})

@api_view(['GET'])
def post_image(request, pk):
    post = get_object_or_404(Post, Q(edge__owner=request.user) | Q(edge__user=request.user), pk=pk)
    return FileResponse(post.image.open('rb'))

@api_view(['GET'])
def recording_file(request, pk):
    recording = get_object_or_404(Recording, pk=pk, edge__owner=request.user)
    f, size = recording.file.open('rb'), recording.file.size
    m = re.match(r'bytes=(\d+)-(\d*)', request.headers.get('Range', ''))
    if not m:
        response = FileResponse(f, content_type='video/mp4')
    else:
        start = int(m[1])
        end = min(int(m[2]) if m[2] else size - 1, start + 2 ** 21 - 1, size - 1)
        f.seek(start)
        response = HttpResponse(f.read(end - start + 1), status=206, content_type='video/mp4')
        response['Content-Range'] = f'bytes {start}-{end}/{size}'
        f.close()
    response['Accept-Ranges'] = 'bytes'
    return response

def edge_of(user):
    if not hasattr(user, 'edge'):
        raise PermissionDenied('Edge 계정만 업로드할 수 있습니다.')
    return user.edge

def fcm():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_file(
        os.environ['FIREBASE_CREDENTIALS'], scopes=['https://www.googleapis.com/auth/firebase.messaging'])
    return AuthorizedSession(creds), creds.project_id

def push(post):
    if not os.environ.get('FIREBASE_CREDENTIALS'):
        return
    session, project = fcm()
    for device in post.edge.owner.devices.all():
        message = {'token': device.token, 'notification': {'title': post.title, 'body': post.edge.name}, 'data': {'post': str(post.pk), 'edge': str(post.edge.pk), 'name': post.edge.name}}
        try:
            r = session.post(f'https://fcm.googleapis.com/v1/projects/{project}/messages:send', json={'message': message}, timeout=10)
        except requests.RequestException:
            continue
        if r.status_code == 404:
            device.delete()

@api_view(['POST'])
def device_register(request):
    Device.objects.update_or_create(token=required(request, 'token'), defaults={'user': request.user})
    return Response(status=201)

class BlogImages(viewsets.ModelViewSet):
    queryset = Post.objects.all()
    serializer_class = PostSerializer
    def get_queryset(self):
        user = self.request.user
        posts = Post.objects.filter(Q(edge__owner=user) | Q(edge__user=user)).order_by('-created_date')
        if self.request.query_params.get('edge'):
            posts = posts.filter(edge_id=self.request.query_params['edge'])
        if self.request.query_params.get('label'):
            posts = posts.filter(title__icontains=self.request.query_params['label'])
        return posts
    def perform_create(self, serializer):
        push(serializer.save(edge=edge_of(self.request.user)))

class Edges(viewsets.ReadOnlyModelViewSet):
    queryset = Edge.objects.all()
    serializer_class = EdgeSerializer
    def get_queryset(self):
        return Edge.objects.filter(owner=self.request.user).annotate(alerts=Count('posts'), last_alert=Max('posts__created_date'))

class Recordings(viewsets.ModelViewSet):
    queryset = Recording.objects.all()
    serializer_class = RecordingSerializer
    def get_queryset(self):
        user = self.request.user
        recordings = Recording.objects.filter(Q(edge__owner=user) | Q(edge__user=user)).order_by('-started')
        if self.request.query_params.get('edge'):
            recordings = recordings.filter(edge_id=self.request.query_params['edge'])
        if self.request.query_params.get('date'):
            recordings = recordings.filter(started__date=self.request.query_params['date'])
        return recordings
    def perform_create(self, serializer):
        serializer.save(edge=edge_of(self.request.user))

def required(request, name):
    if request.data.get(name) is None:
        raise ValidationError(f'{name}가 필요합니다.')
    return request.data[name]

def expire_sessions():
    now = timezone.now()
    Session.objects.filter(state='requested', updated__lt=now - timedelta(seconds=30)).update(state='failed', ice_servers=None)
    Session.objects.filter(state__in=['offered', 'answered'], updated__lt=now - timedelta(seconds=60)).update(state='failed', ice_servers=None)

@api_view(['GET'])
def edge_poll(request):
    edge = edge_of(request.user)
    edge.last_seen = timezone.now()
    edge.save(update_fields=['last_seen'])
    expire_sessions()
    return Response(SessionSerializer(edge.sessions.filter(state='requested'), many=True).data)

class Sessions(mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Session.objects.all()
    serializer_class = SessionSerializer
    def get_queryset(self):
        expire_sessions()
        user = self.request.user
        return Session.objects.filter(Q(user=user) | Q(edge__user=user))
    def perform_create(self, serializer):
        edge = serializer.validated_data['edge']
        edge.sessions.exclude(state__in=['failed', 'closed']).update(state='closed', ice_servers=None)
        serializer.save(user=self.request.user)
    def transition(self, request, role, before, after, **fields):
        session = self.get_object()
        if request.user != (session.edge.user if role == 'edge' else session.user):
            raise PermissionDenied()
        if session.state not in before:
            raise ValidationError(f'{session.state} 상태에서는 {after}(으)로 바꿀 수 없습니다.')
        session.state = after
        for name, value in fields.items():
            setattr(session, name, value)
        if after in ('connected', 'failed', 'closed'):
            session.ice_servers = None
        session.save()
        return Response(SessionSerializer(session).data)
    @action(detail=True, methods=['put'])
    def offer(self, request, pk=None):
        return self.transition(request, 'edge', ['requested'], 'offered', offer_sdp=required(request, 'sdp'), ice_servers=required(request, 'ice_servers'))
    @action(detail=True, methods=['put'])
    def answer(self, request, pk=None):
        return self.transition(request, 'user', ['offered'], 'answered', answer_sdp=required(request, 'sdp'))
    def partial_update(self, request, pk=None):
        session = self.get_object()
        after = request.data.get('state')
        if after not in ('connected', 'failed', 'closed'):
            raise ValidationError('state는 connected, failed, closed 중 하나입니다.')
        role = 'edge' if request.user == session.edge.user else 'user'
        before = ['answered', 'connected'] if after == 'connected' else ['requested', 'offered', 'answered', 'connected']
        return self.transition(request, role, before, after)
