from django.shortcuts import render, get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from .models import Post
from .serializers import PostSerializer

def post_list(request):
    posts = Post.objects.filter(published_date__lte=timezone.now()).order_by('-published_date')
    return render(request, 'blog/post_list.html', {'posts': posts})

def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    return render(request, 'blog/post_detail.html', {'post': post})

class BlogImages(viewsets.ModelViewSet):
    queryset = Post.objects.order_by('-published_date', '-id')
    serializer_class = PostSerializer
    def perform_create(self, serializer):
        serializer.save(edge=self.request.user.edge)
