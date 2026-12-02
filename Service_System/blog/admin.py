from django.contrib import admin
from .models import Device, Edge, Post, Recording, Session

admin.site.register(Edge)
admin.site.register(Post)
admin.site.register(Session)
admin.site.register(Recording)
admin.site.register(Device)
