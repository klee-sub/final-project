from blog.models import Edge, Post, Recording
from django.urls import reverse
from rest_framework import serializers

class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ('id', 'edge', 'title', 'text', 'confidence', 'read', 'created_date', 'published_date', 'image')
        read_only_fields = ('edge',)

class EdgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Edge
        fields = ('id', 'name', 'online', 'last_seen')

class RecordingSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    class Meta:
        model = Recording
        fields = ('id', 'edge', 'file', 'url', 'started', 'ended')
        read_only_fields = ('edge',)
        extra_kwargs = {'file': {'write_only': True}}
    def get_url(self, obj):
        return self.context['request'].build_absolute_uri(reverse('recording_file', args=[obj.pk]))
