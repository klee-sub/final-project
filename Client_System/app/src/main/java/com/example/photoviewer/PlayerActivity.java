package com.example.photoviewer;

import android.media.MediaPlayer;
import android.media.PlaybackParams;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.MediaController;
import android.widget.VideoView;
import androidx.appcompat.app.AppCompatActivity;
import java.util.Map;

public class PlayerActivity extends AppCompatActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_player);
        VideoView video = findViewById(R.id.video);
        video.setMediaController(new MediaController(this));
        video.setVideoURI(Uri.parse(getIntent().getStringExtra("url")), Map.of("Authorization", "Token " + Api.token));
        video.setOnPreparedListener(mp -> {
            mp.seekTo(getIntent().getIntExtra("start", 0) * 1000L, MediaPlayer.SEEK_CLOSEST);
            mp.start();
            LinearLayout speeds = findViewById(R.id.speeds);
            for (float speed : new float[]{0.5f, 1, 2, 4}) {
                Button b = new Button(this);
                b.setText(speed + "x");
                b.setOnClickListener(v -> mp.setPlaybackParams(new PlaybackParams().setSpeed(speed)));
                speeds.addView(b);
            }
            String[] labels = getIntent().getStringArrayExtra("labels");
            int[] offsets = getIntent().getIntArrayExtra("offsets");
            LinearLayout alerts = findViewById(R.id.alerts);
            for (int i = 0; i < labels.length; i++) {
                long offset = offsets[i] * 1000L;
                Button b = new Button(this);
                b.setText(labels[i]);
                b.setOnClickListener(v -> mp.seekTo(offset, MediaPlayer.SEEK_CLOSEST));
                alerts.addView(b);
            }
        });
    }
}
