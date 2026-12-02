import re

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max
from django.http import FileResponse, HttpResponse
from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied
from .models import Edge, Post, Recording
from .serializers import EdgeSerializer, PostSerializer, RecordingSerializer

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
        serializer.save(edge=edge_of(self.request.user))

class Edges(viewsets.ReadOnlyModelViewSet):
    queryset = Edge.objects.all()
    serializer_class = EdgeSerializer
    def get_queryset(self):
        return Edge.objects.filter(owner=self.request.user)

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
