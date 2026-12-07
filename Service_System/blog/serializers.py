from blog.models import Edge, Post, Recording, Session
from django.urls import reverse
from rest_framework import serializers

class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ('id', 'edge', 'title', 'text', 'confidence', 'read', 'created_date', 'published_date', 'image')
        read_only_fields = ('edge',)
    def to_representation(self, obj):
        data = super().to_representation(obj)
        data['image'] = self.context['request'].build_absolute_uri(reverse('post_image', args=[obj.pk]))
        return data

class EdgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Edge
        fields = ('id', 'name', 'online', 'last_seen', 'alerts', 'last_alert')
    alerts = serializers.IntegerField(read_only=True)
    last_alert = serializers.DateTimeField(read_only=True)

class RecordingSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    class Meta:
        model = Recording
        fields = ('id', 'edge', 'file', 'url', 'started', 'ended')
        read_only_fields = ('edge',)
        extra_kwargs = {'file': {'write_only': True}}
    def get_url(self, obj):
        return self.context['request'].build_absolute_uri(reverse('recording_file', args=[obj.pk]))

class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Session
        fields = ('id', 'edge', 'state', 'offer_sdp', 'answer_sdp', 'ice_servers', 'created', 'updated')
        read_only_fields = ('state', 'offer_sdp', 'answer_sdp', 'ice_servers')
    def validate_edge(self, edge):
        if edge.owner != self.context['request'].user:
            raise serializers.ValidationError('내 Edge가 아닙니다.')
        return edge
