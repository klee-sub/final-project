from blog.models import Post
from rest_framework import serializers

class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ('id', 'edge', 'title', 'text', 'confidence', 'read', 'created_date', 'published_date', 'image')
        read_only_fields = ('edge',)
