import io
import os
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest import mock

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Device, Edge, Post, Recording, Session


def jpeg():
    buf = io.BytesIO()
    Image.new('RGB', (1, 1)).save(buf, 'JPEG')
    return SimpleUploadedFile('capture.jpg', buf.getvalue(), 'image/jpeg')


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class PostTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner-5682', password='test-password')
        self.edge_user = User.objects.create_user(username='edge-5682', password='test-password')
        self.edge = Edge.objects.create(name='pc-5682', owner=self.owner, user=self.edge_user)

    def test_edge_upload(self):
        self.client.force_authenticate(self.edge_user)
        response = self.client.post(reverse('post-list'), {
            'title': 'error_dialog', 'confidence': 0.9,
            'image': jpeg(),
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        post = Post.objects.get()
        self.assertEqual(post.edge, self.edge)
        self.assertTrue(response.data['image'].endswith(reverse('post_image', args=[post.pk])))
        self.assertEqual(self.client.get(response.data['image']).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/media/' + post.image.name).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(get_user_model().objects.create_user(username='other-5682'))
        self.assertEqual(self.client.get(response.data['image']).status_code, status.HTTP_404_NOT_FOUND)

    def test_api(self):
        post = Post.objects.create(edge=self.edge, title='crash', image='images/test.jpg')
        self.assertEqual(self.client.get(reverse('post-list')).status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(reverse('post-list'), {'title': 'x', 'image': jpeg()}, format='multipart').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual([p['title'] for p in self.client.get(reverse('post-list'), {'label': 'cra'}).data], ['crash'])
        self.client.patch(reverse('post-detail', args=[post.pk]), {'read': True})
        self.assertTrue(Post.objects.get().read)
        edge = self.client.get(reverse('edge-list')).data[0]
        self.assertEqual((edge['name'], edge['alerts'], edge['last_alert'] is not None), (self.edge.name, 1, True))

        self.client.force_authenticate(self.edge_user)
        now = timezone.now()
        response = self.client.post(reverse('recording-list'), {
            'file': SimpleUploadedFile('r.mp4', b'0123456789', 'video/mp4'), 'started': now, 'ended': now,
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.client.get(reverse('edge-list')).data, [])

        self.client.force_authenticate(self.owner)
        self.assertTrue(self.client.get(reverse('recording-list')).data[0]['url'].endswith(reverse('recording_file', args=[response.data['id']])))

        other = get_user_model().objects.create_user(username='other-5682')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(reverse('post-list')).data, [])
        self.assertEqual(self.client.get(reverse('recording-list')).data, [])
        self.assertEqual(self.client.patch(reverse('post-detail', args=[post.pk]), {'read': False}).status_code, status.HTTP_404_NOT_FOUND)

    def test_push(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(reverse('device_register'), {'token': 't1'}).status_code, status.HTTP_201_CREATED)
        self.client.post(reverse('device_register'), {'token': 't1'})
        self.assertEqual(Device.objects.get().user, self.owner)

        session = mock.Mock()
        session.post.return_value.status_code = 404
        self.client.force_authenticate(self.edge_user)
        with mock.patch.dict(os.environ, {'FIREBASE_CREDENTIALS': 'key.json'}), mock.patch('blog.views.fcm', return_value=(session, 'proj')):
            self.client.post(reverse('post-list'), {'title': 'crash', 'image': jpeg()}, format='multipart')
        url, = session.post.call_args.args
        message = session.post.call_args.kwargs['json']['message']
        self.assertEqual((url, message['token'], message['notification']['title']), ('https://fcm.googleapis.com/v1/projects/proj/messages:send', 't1', 'crash'))
        self.assertEqual((message['data']['edge'], message['data']['name']), (str(self.edge.pk), self.edge.name))
        self.assertFalse(Device.objects.exists())

    def test_signaling(self):
        ice = [{'urls': ['stun:stun.cloudflare.com:3478']}]
        self.client.force_authenticate(self.owner)
        sid = self.client.post(reverse('session-list'), {'edge': self.edge.pk}).data['id']
        self.assertEqual(self.client.put(reverse('session-answer', args=[sid]), {'sdp': 'a'}).status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(self.edge_user)
        self.assertEqual([s['id'] for s in self.client.get(reverse('edge_poll')).data], [sid])
        self.assertIsNotNone(Edge.objects.get().last_seen)
        self.assertEqual(self.client.put(reverse('session-offer', args=[sid]), {'sdp': 'o'}, format='json').status_code, status.HTTP_400_BAD_REQUEST)
        self.client.put(reverse('session-offer', args=[sid]), {'sdp': 'o', 'ice_servers': ice}, format='json')

        self.client.force_authenticate(self.owner)
        data = self.client.get(reverse('session-detail', args=[sid])).data
        self.assertEqual((data['state'], data['offer_sdp'], data['ice_servers']), ('offered', 'o', ice))
        self.client.put(reverse('session-answer', args=[sid]), {'sdp': 'a'})

        self.client.force_authenticate(self.edge_user)
        self.assertEqual(self.client.get(reverse('session-detail', args=[sid])).data['answer_sdp'], 'a')
        self.client.patch(reverse('session-detail', args=[sid]), {'state': 'connected'})
        self.assertEqual(Session.objects.get().ice_servers, None)

        self.client.force_authenticate(self.owner)
        sid2 = self.client.post(reverse('session-list'), {'edge': self.edge.pk}).data['id']
        self.assertEqual(Session.objects.get(pk=sid).state, 'closed')
        Session.objects.filter(pk=sid2).update(updated=timezone.now() - timedelta(seconds=31))
        self.assertEqual(self.client.get(reverse('session-detail', args=[sid2])).data['state'], 'failed')

        other = get_user_model().objects.create_user(username='other-5682')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(reverse('session-list'), {'edge': self.edge.pk}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(reverse('session-detail', args=[sid2])).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(reverse('edge_poll')).status_code, status.HTTP_403_FORBIDDEN)

    def test_list_and_detail(self):
        post = Post.objects.create(edge=self.edge, title='crash', image='images/test.jpg', published_date=timezone.now())
        self.assertEqual(self.client.get(reverse('post_list')).status_code, status.HTTP_302_FOUND)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse('post_list')), post.title)
        self.assertContains(self.client.get(reverse('post_detail', args=[post.pk])), post.title)
        self.assertTrue(Post.objects.get().read)
        self.assertContains(self.client.get(reverse('edge_list')), self.edge.name)
        self.assertContains(self.client.get(reverse('edge_live', args=[self.edge.pk])), self.edge.name)
        self.client.force_login(self.edge_user)
        self.assertNotContains(self.client.get(reverse('post_list')), post.title)
        self.assertEqual(self.client.get(reverse('post_detail', args=[post.pk])).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(reverse('edge_live', args=[self.edge.pk])).status_code, status.HTTP_404_NOT_FOUND)

    def test_recording(self):
        now = timezone.now()
        recording = Recording(edge=self.edge, started=now - timedelta(minutes=1), ended=now + timedelta(minutes=1))
        recording.file.save('test.mp4', ContentFile(b'0123456789'))
        post = Post.objects.create(edge=self.edge, title='crash', image='images/test.jpg', created_date=now)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse('recording_list')), self.edge.name)
        self.assertContains(self.client.get(reverse('recording_detail', args=[recording.pk])), 'data-seek="60"')
        self.assertContains(self.client.get(reverse('post_detail', args=[post.pk])), '?t=50')
        response = self.client.get(reverse('recording_file', args=[recording.pk]), HTTP_RANGE='bytes=2-5')
        self.assertEqual((response.status_code, response.content, response['Content-Range']), (206, b'2345', 'bytes 2-5/10'))
        self.client.force_login(self.edge_user)
        self.assertEqual(self.client.get(reverse('recording_detail', args=[recording.pk])).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(reverse('recording_file', args=[recording.pk])).status_code, status.HTTP_404_NOT_FOUND)

    def test_publish_and_string(self):
        post = Post.objects.create(edge=self.edge, title='crash', image='images/test.jpg')
        self.assertEqual(str(post), 'crash')
        post.publish()
        self.assertIsNotNone(Post.objects.get().published_date)
