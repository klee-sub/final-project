import uuid
from datetime import timedelta
from django.db import models
from django.utils import timezone

class Edge(models.Model):
    name = models.CharField(max_length=100)
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='edges')
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='edge')
    last_seen = models.DateTimeField(blank=True, null=True)
    @property
    def online(self):
        return self.last_seen is not None and timezone.now() - self.last_seen < timedelta(seconds=30)
    def __str__(self):
        return self.name

class Device(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='devices')
    token = models.CharField(max_length=255, unique=True)

class Session(models.Model):
    STATES = [(s, s) for s in ('requested', 'offered', 'answered', 'connected', 'failed', 'closed')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    edge = models.ForeignKey(Edge, on_delete=models.CASCADE, related_name='sessions')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    state = models.CharField(max_length=10, choices=STATES, default='requested')
    offer_sdp = models.TextField(blank=True)
    answer_sdp = models.TextField(blank=True)
    ice_servers = models.JSONField(blank=True, null=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

class Post(models.Model):
    edge = models.ForeignKey(Edge, on_delete=models.CASCADE, related_name='posts')
    title = models.CharField(max_length=200)
    text = models.TextField(blank=True)
    confidence = models.FloatField(default=0)
    read = models.BooleanField(default=False)
    created_date = models.DateTimeField(default=timezone.now)
    published_date = models.DateTimeField(blank=True, null=True)
    image = models.ImageField(upload_to='images/%Y/%m/%d/')
    def publish(self):
        self.published_date = timezone.now()
        self.save()
    def __str__(self):
        return self.title

class Recording(models.Model):
    edge = models.ForeignKey(Edge, on_delete=models.CASCADE, related_name='recordings')
    file = models.FileField(upload_to='recordings/%Y/%m/%d/')
    started = models.DateTimeField()
    ended = models.DateTimeField()
