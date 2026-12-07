package com.example.photoviewer;

import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import androidx.core.app.NotificationCompat;
import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;

public class PushService extends FirebaseMessagingService {
    @Override
    public void onNewToken(String token) {
        register(token);
    }

    static void register(String token) {
        if (Api.token != null) Api.IO.execute(() -> {
            try {
                Api.request("POST", "/api_root/device/", "{\"token\": \"" + token + "\"}");
            } catch (Exception ignored) {
            }
        });
    }

    @Override
    public void onMessageReceived(RemoteMessage message) {
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("alerts", "알림", NotificationManager.IMPORTANCE_HIGH));
        int id = (int) System.currentTimeMillis();
        Intent intent = new Intent(this, LiveActivity.class).putExtra("edge", Integer.parseInt(message.getData().get("edge"))).putExtra("name", message.getData().get("name"));
        PendingIntent open = PendingIntent.getActivity(this, id, intent, PendingIntent.FLAG_IMMUTABLE);
        manager.notify(id, new NotificationCompat.Builder(this, "alerts")
                .setSmallIcon(R.drawable.ic_launcher_foreground)
                .setContentTitle(message.getNotification().getTitle())
                .setContentText(message.getNotification().getBody())
                .setContentIntent(open)
                .setAutoCancel(true)
                .build());
    }
}
