from django.urls import path, include
from rest_framework import routers
from . import views
from django.contrib.auth import views as auth_views

router = routers.DefaultRouter()
router.register('Post', views.BlogImages)
router.register('Edge', views.Edges)
router.register('Recording', views.Recordings)
router.register('Session', views.Sessions)

urlpatterns = [
    path('', views.post_list, name='post_list'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('post/<int:pk>/image/', views.post_image, name='post_image'),
    path('edges/', views.edge_list, name='edge_list'),
    path('recordings/', views.recording_list, name='recording_list'),
    path('recordings/<int:pk>/', views.recording_detail, name='recording_detail'),
    path('recordings/<int:pk>/file/', views.recording_file, name='recording_file'),
    path('edges/<int:pk>/live/', views.edge_live, name='edge_live'),
    path('login/', auth_views.LoginView.as_view(template_name='blog/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
    path('api_root/edge/poll/', views.edge_poll, name='edge_poll'),
    path('api_root/device/', views.device_register, name='device_register'),
    path('api_root/', include(router.urls)),
]
