from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max
from django.shortcuts import render, get_object_or_404
from rest_framework import viewsets
from .models import Edge, Post
from .serializers import PostSerializer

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
    return render(request, 'blog/post_detail.html', {'post': post})

@login_required
def edge_list(request):
    edges = Edge.objects.filter(owner=request.user).annotate(alerts=Count('posts'), last_alert=Max('posts__created_date'))
    return render(request, 'blog/edge_list.html', {'edges': edges})

@login_required
def edge_live(request, pk):
    edge = get_object_or_404(Edge, pk=pk, owner=request.user)
    return render(request, 'blog/edge_live.html', {'edge': edge})

class BlogImages(viewsets.ModelViewSet):
    queryset = Post.objects.order_by('-published_date', '-id')
    serializer_class = PostSerializer
    def perform_create(self, serializer):
        serializer.save(edge=self.request.user.edge)
