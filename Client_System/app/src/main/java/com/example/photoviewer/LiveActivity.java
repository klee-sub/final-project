package com.example.photoviewer;

import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.MotionEvent;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;
import org.json.JSONArray;
import org.json.JSONObject;
import org.webrtc.DataChannel;
import org.webrtc.DefaultVideoDecoderFactory;
import org.webrtc.EglBase;
import org.webrtc.IceCandidate;
import org.webrtc.MediaConstraints;
import org.webrtc.MediaStream;
import org.webrtc.PeerConnection;
import org.webrtc.PeerConnectionFactory;
import org.webrtc.RendererCommon;
import org.webrtc.RtpReceiver;
import org.webrtc.SdpObserver;
import org.webrtc.SessionDescription;
import org.webrtc.SurfaceViewRenderer;
import org.webrtc.VideoTrack;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class LiveActivity extends AppCompatActivity {
    private static final String[][][] KEYS = {
            {{"Esc", "esc"}, {"Tab", "tab"}, {"Enter", "enter"}, {"Ctrl+C", "ctrl,c"}, {"Ctrl+V", "ctrl,v"}, {"Alt+Tab", "alt,tab"}},
            {{"Bksp", "backspace"}, {"Del", "delete"}, {"←", "arrowleft"}, {"↑", "arrowup"}, {"↓", "arrowdown"}, {"→", "arrowright"}}};
    private final EglBase egl = EglBase.create();
    private PeerConnectionFactory factory;
    private PeerConnection pc;
    private DataChannel input, nl;
    private String session;
    private SurfaceViewRenderer video;
    private TextView state;
    private float lastX, lastY, downX, downY;
    private boolean moved, dragging;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable click = () -> send(input, json("t", "click", "btn", "left", "n", 1));
    private final Runnable hold = () -> {
        dragging = true;
        send(input, json("t", "down", "btn", "left"));
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_live);
        setTitle(getIntent().getStringExtra("name"));
        state = findViewById(R.id.state);
        video = findViewById(R.id.video);
        video.init(egl.getEglBaseContext(), null);
        video.setScalingType(RendererCommon.ScalingType.SCALE_ASPECT_FIT);
        PeerConnectionFactory.initialize(PeerConnectionFactory.InitializationOptions.builder(this).createInitializationOptions());
        factory = PeerConnectionFactory.builder().setVideoDecoderFactory(new DefaultVideoDecoderFactory(egl.getEglBaseContext())).createPeerConnectionFactory();

        findViewById(R.id.connect).setOnClickListener(v -> connect());
        findViewById(R.id.disconnect).setOnClickListener(v -> close("closed", "연결 종료"));
        findViewById(R.id.touchpad).setOnTouchListener((v, e) -> touch(e));
        LinearLayout keys = findViewById(R.id.keys);
        for (String[][] row : KEYS) {
            LinearLayout line = new LinearLayout(this);
            keys.addView(line);
            for (String[] k : row) {
                Button b = new Button(this);
                b.setText(k[0]);
                b.setAllCaps(false);
                b.setTextSize(12);
                b.setOnClickListener(v -> {
                    String[] parts = k[1].split(",");
                    send(input, parts.length > 1 ? json("t", "combo", "keys", new JSONArray(List.of(parts))) : json("t", "key", "key", parts[0]));
                });
                line.addView(b, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
            }
        }
        EditText text = findViewById(R.id.text), command = findViewById(R.id.nl);
        findViewById(R.id.send).setOnClickListener(v -> {
            send(input, json("t", "text", "s", text.getText().toString()));
            text.setText("");
        });
        findViewById(R.id.run).setOnClickListener(v -> {
            send(nl, json("t", "cmd", "id", UUID.randomUUID().toString(), "text", command.getText().toString()));
            ((TextView) findViewById(R.id.nlState)).setText("요청: " + command.getText());
            command.setText("");
        });
    }

    private static JSONObject json(Object... kv) {
        try {
            JSONObject o = new JSONObject();
            for (int i = 0; i < kv.length; i += 2) o.put((String) kv[i], kv[i + 1]);
            return o;
        } catch (Exception e) {
            throw new IllegalArgumentException(e);
        }
    }

    private void send(DataChannel channel, JSONObject msg) {
        if (channel != null && channel.state() == DataChannel.State.OPEN)
            channel.send(new DataChannel.Buffer(ByteBuffer.wrap(msg.toString().getBytes(StandardCharsets.UTF_8)), false));
    }

    private boolean touch(MotionEvent e) {
        float x = e.getX(), y = e.getY();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                downX = lastX = x;
                downY = lastY = y;
                moved = dragging = false;
                handler.postDelayed(hold, 400);
                break;
            case MotionEvent.ACTION_MOVE:
                if (Math.hypot(x - downX, y - downY) > 10) {
                    moved = true;
                    handler.removeCallbacks(hold);
                }
                if (e.getPointerCount() > 1) {
                    if (Math.abs(y - lastY) > 20) send(input, json("t", "scroll", "dy", y > lastY ? -1 : 1));
                    else return true;
                } else {
                    send(input, json("t", "move", "dx", Math.round((x - lastX) * 1.5), "dy", Math.round((y - lastY) * 1.5)));
                }
                lastX = x;
                lastY = y;
                break;
            case MotionEvent.ACTION_UP:
                handler.removeCallbacks(hold);
                if (dragging) {
                    send(input, json("t", "up", "btn", "left"));
                } else if (!moved && handler.hasCallbacks(click)) {
                    handler.removeCallbacks(click);
                    send(input, json("t", "click", "btn", "left", "n", 2));
                } else if (!moved) {
                    handler.postDelayed(click, 250);
                }
                break;
        }
        return true;
    }

    private void ui(Runnable r) {
        runOnUiThread(r);
    }

    private void connect() {
        findViewById(R.id.connect).setEnabled(false);
        state.setText("연결 요청");
        Api.IO.execute(() -> {
            try {
                session = new JSONObject(Api.request("POST", "/api_root/Session/", json("edge", getIntent().getIntExtra("edge", 0)).toString())).getString("id");
                JSONObject s = null;
                for (int i = 0; i < 60; i++) {
                    s = new JSONObject(Api.request("GET", "/api_root/Session/" + session + "/", null));
                    if (!s.getString("state").equals("requested")) break;
                    Thread.sleep(1000);
                }
                if (!s.getString("state").equals("offered")) throw new IllegalStateException(s.getString("state"));
                ui(() -> state.setText("연결 중"));
                answer(s);
            } catch (Exception e) {
                close("failed", "연결 실패");
            }
        });
    }

    private void answer(JSONObject s) throws Exception {
        List<PeerConnection.IceServer> servers = new ArrayList<>();
        JSONArray list = s.getJSONArray("ice_servers");
        for (int i = 0; i < list.length(); i++) {
            JSONObject o = list.getJSONObject(i);
            Object urls = o.get("urls");
            List<String> u = new ArrayList<>();
            if (urls instanceof JSONArray) for (int j = 0; j < ((JSONArray) urls).length(); j++) u.add(((JSONArray) urls).getString(j));
            else u.add((String) urls);
            servers.add(PeerConnection.IceServer.builder(u).setUsername(o.optString("username")).setPassword(o.optString("credential")).createIceServer());
        }
        PeerConnection.RTCConfiguration config = new PeerConnection.RTCConfiguration(servers);
        CountDownLatch gathered = new CountDownLatch(1);
        pc = factory.createPeerConnection(config, new PeerConnection.Observer() {
            @Override public void onIceGatheringChange(PeerConnection.IceGatheringState s) { if (s == PeerConnection.IceGatheringState.COMPLETE) gathered.countDown(); }
            @Override public void onConnectionChange(PeerConnection.PeerConnectionState s) {
                if (s == PeerConnection.PeerConnectionState.CONNECTED) {
                    patch("connected");
                    ui(() -> {
                        state.setText("연결됨");
                        findViewById(R.id.disconnect).setEnabled(true);
                    });
                } else if (s == PeerConnection.PeerConnectionState.FAILED) {
                    close("failed", "연결 실패");
                }
            }
            @Override public void onAddTrack(RtpReceiver receiver, MediaStream[] streams) {
                if (receiver.track() instanceof VideoTrack) ((VideoTrack) receiver.track()).addSink(video);
            }
            @Override public void onDataChannel(DataChannel channel) {
                if (channel.label().equals("input")) input = channel;
                if (channel.label().equals("nl")) {
                    nl = channel;
                    channel.registerObserver(new DataChannel.Observer() {
                        @Override public void onBufferedAmountChange(long l) {}
                        @Override public void onStateChange() {}
                        @Override public void onMessage(DataChannel.Buffer buffer) {
                            byte[] b = new byte[buffer.data.remaining()];
                            buffer.data.get(b);
                            JSONObject m;
                            try { m = new JSONObject(new String(b, StandardCharsets.UTF_8)); } catch (Exception e) { return; }
                            String label = Map.of("running", "실행 중", "done", "완료", "error", "오류").getOrDefault(m.optString("state"), "");
                            String msg = m.optString("msg");
                            ui(() -> ((TextView) findViewById(R.id.nlState)).setText(label + ": " + msg));
                        }
                    });
                }
            }
            @Override public void onSignalingChange(PeerConnection.SignalingState s) {}
            @Override public void onIceConnectionChange(PeerConnection.IceConnectionState s) {}
            @Override public void onIceConnectionReceivingChange(boolean b) {}
            @Override public void onIceCandidate(IceCandidate c) {}
            @Override public void onIceCandidatesRemoved(IceCandidate[] c) {}
            @Override public void onAddStream(MediaStream s) {}
            @Override public void onRemoveStream(MediaStream s) {}
            @Override public void onRenegotiationNeeded() {}
        });
        sdp(o -> pc.setRemoteDescription(o, new SessionDescription(SessionDescription.Type.OFFER, s.getString("offer_sdp"))));
        SessionDescription answer = sdp(o -> pc.createAnswer(o, new MediaConstraints()));
        sdp(o -> pc.setLocalDescription(o, answer));
        gathered.await(5, TimeUnit.SECONDS);
        Api.request("PUT", "/api_root/Session/" + session + "/answer/", json("sdp", pc.getLocalDescription().description).toString());
    }

    private interface SdpCall { void run(SdpObserver observer) throws Exception; }

    private SessionDescription sdp(SdpCall call) throws Exception {
        CountDownLatch latch = new CountDownLatch(1);
        SessionDescription[] result = new SessionDescription[1];
        String[] error = new String[1];
        call.run(new SdpObserver() {
            @Override public void onCreateSuccess(SessionDescription d) { result[0] = d; latch.countDown(); }
            @Override public void onSetSuccess() { latch.countDown(); }
            @Override public void onCreateFailure(String e) { error[0] = e; latch.countDown(); }
            @Override public void onSetFailure(String e) { error[0] = e; latch.countDown(); }
        });
        latch.await();
        if (error[0] != null) throw new IllegalStateException(error[0]);
        return result[0];
    }

    private void patch(String s) {
        String id = session;
        if (id != null) Api.IO.execute(() -> {
            try {
                Api.request("PATCH", "/api_root/Session/" + id + "/", json("state", s).toString());
            } catch (Exception ignored) {
            }
        });
    }

    private void close(String s, String text) {
        patch(s);
        PeerConnection old = pc;
        pc = null;
        input = nl = null;
        session = null;
        if (old != null) old.close();
        ui(() -> {
            state.setText(text);
            findViewById(R.id.connect).setEnabled(true);
            findViewById(R.id.disconnect).setEnabled(false);
        });
    }

    @Override
    protected void onDestroy() {
        close("closed", "연결 종료");
        video.release();
        factory.dispose();
        egl.release();
        super.onDestroy();
    }
}
