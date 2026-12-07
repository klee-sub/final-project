package com.example.photoviewer;

import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.content.Intent;
import android.net.Uri;
import android.graphics.BitmapFactory;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;
import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import com.google.firebase.FirebaseApp;
import com.google.firebase.messaging.FirebaseMessaging;
import org.json.JSONArray;
import org.json.JSONObject;
import android.widget.ImageView;
import java.time.Duration;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MainActivity extends AppCompatActivity {
    private TextView textView;
    private final Handler pollingHandler = new Handler(Looper.getMainLooper());
    private final Runnable pollingTask = new Runnable() {
        @Override
        public void run() {
            onClickDownload(null);
            pollingHandler.postDelayed(this, 10000);
        }
    };
    private TokenStore tokenStore;
    private List<PostItem> allPosts = new ArrayList<>();
    private ImageAdapter adapter;
    private final Map<Integer, String> edges = new HashMap<>(), edgeNames = new HashMap<>();
    private Integer edgeFilter;
    private String labelFilter, recordingDate;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        setContentView(R.layout.activity_main);
        textView = findViewById(R.id.textView);
        tokenStore = new TokenStore(this);
        Api.token = tokenStore.load();
        if (Api.token != null) findViewById(R.id.btn_login).setVisibility(View.GONE);
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.main), (view, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return insets;
        });
        if (Api.token == null) showLoginDialog();
        else startClient();
        String edge = getIntent().getStringExtra("edge");
        if (Api.token != null && edge != null)
            startActivity(new Intent(this, LiveActivity.class).putExtra("edge", Integer.parseInt(edge)).putExtra("name", getIntent().getStringExtra("name")));
    }

    private void startClient() {
        if (!FirebaseApp.getApps(this).isEmpty()) {
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 0);
            FirebaseMessaging.getInstance().getToken().addOnSuccessListener(PushService::register);
        }
        onClickDownload(null);
        pollingHandler.removeCallbacks(pollingTask);
        pollingHandler.postDelayed(pollingTask, 10000);
    }

    public void onClickLogin(View view) {
        showLoginDialog();
    }

    private void showLoginDialog() {
        View v = getLayoutInflater().inflate(R.layout.dialog_login, null);
        EditText user = v.findViewById(R.id.loginUsername), pass = v.findViewById(R.id.loginPassword);
        new AlertDialog.Builder(this)
                .setTitle("로그인")
                .setView(v)
                .setNegativeButton("취소", null)
                .setPositiveButton("로그인", (d, w) -> login(user.getText().toString().trim(), pass.getText().toString()))
                .show();
    }

    private void login(String username, String password) {
        Api.IO.execute(() -> {
            try {
                String body = new JSONObject().put("username", username).put("password", password).toString();
                String token = new JSONObject(Api.request("POST", "/api-token-auth/", body)).getString("token");
                runOnUiThread(() -> {
                    Api.token = token;
                    tokenStore.save(token);
                    findViewById(R.id.btn_login).setVisibility(View.GONE);
                    startClient();
                });
            } catch (Exception e) {
                runOnUiThread(() -> Toast.makeText(this, "로그인 실패: " + e.getMessage(), Toast.LENGTH_LONG).show());
            }
        });
    }

    @Override
    protected void onDestroy() {
        pollingHandler.removeCallbacks(pollingTask);
        super.onDestroy();
    }

    public void onClickDownload(View view) {
        Api.IO.execute(() -> {
            try {
                JSONArray list = new JSONArray(Api.request("GET", "/api_root/Edge/", null));
                Map<Integer, String> names = new HashMap<>(), labels = new HashMap<>();
                for (int i = 0; i < list.length(); i++) {
                    JSONObject e = list.getJSONObject(i);
                    names.put(e.getInt("id"), e.getString("name"));
                    String last = e.isNull("last_alert") ? "" : ", 최근 " + e.getString("last_alert").substring(5, 16).replace('T', ' ');
                    labels.put(e.getInt("id"), e.getString("name") + (e.getBoolean("online") ? " (온라인)" : " (오프라인)") + "\n알림 " + e.getInt("alerts") + last);
                }
                JSONArray posts = new JSONArray(Api.request("GET", query("/api_root/Post/", "label", labelFilter), null));
                List<PostItem> result = new ArrayList<>();
                for (int i = 0; i < posts.length(); i++) {
                    JSONObject p = posts.getJSONObject(i);
                    byte[] image = Api.bytes(Api.open(p.getString("image")));
                    String created = p.getString("created_date");
                    String meta = names.get(p.getInt("edge")) + ", " + String.format("%.2f", p.getDouble("confidence")) + ", " + created.substring(0, 19).replace('T', ' ');
                    result.add(new PostItem(p.getInt("id"), p.getInt("edge"), BitmapFactory.decodeByteArray(image, 0, image.length), p.getString("title"), meta, created, p.getBoolean("read")));
                }
                runOnUiThread(() -> {
                    edges.clear();
                    edges.putAll(labels);
                    edgeNames.clear();
                    edgeNames.putAll(names);
                    allPosts = result;
                    renderPosts();
                });
            } catch (Api.HttpError e) {
                if (e.code == 401) runOnUiThread(() -> {
                    Api.token = null;
                    tokenStore.clear();
                    findViewById(R.id.btn_login).setVisibility(View.VISIBLE);
                    showLoginDialog();
                });
            } catch (Exception e) {
                runOnUiThread(() -> textView.setText("로드 실패: " + e.getMessage()));
            }
        });
    }

    private void renderPosts() {
        textView.setText("알림 " + allPosts.size() + "개");
        if (adapter == null) {
            adapter = new ImageAdapter(allPosts, this::showPost);
            RecyclerView r = findViewById(R.id.recyclerView);
            r.setLayoutManager(new LinearLayoutManager(MainActivity.this));
            r.setAdapter(adapter);
        } else {
            adapter.update(allPosts);
        }
    }

    private void showPost(PostItem post) {
        ImageView image = new ImageView(this);
        image.setImageBitmap(post.image);
        image.setAdjustViewBounds(true);
        new AlertDialog.Builder(this).setTitle(post.title).setMessage(post.text).setView(image)
                .setPositiveButton("닫기", null)
                .setNegativeButton("원격 접속", (d, w) -> live(post.edge))
                .setNeutralButton("녹화 보기", (d, w) -> Api.IO.execute(() -> {
                    try {
                        JSONArray list = new JSONArray(Api.request("GET", "/api_root/Recording/?edge=" + post.edge, null));
                        OffsetDateTime at = OffsetDateTime.parse(post.created);
                        for (int i = 0; i < list.length(); i++) {
                            JSONObject r = list.getJSONObject(i);
                            if (!at.isBefore(OffsetDateTime.parse(r.getString("started"))) && !at.isAfter(OffsetDateTime.parse(r.getString("ended")))) {
                                runOnUiThread(() -> play(r, Math.max(0, seconds(r, post.created) - 10)));
                                return;
                            }
                        }
                        runOnUiThread(() -> Toast.makeText(this, "해당 시점의 녹화가 없습니다.", Toast.LENGTH_LONG).show());
                    } catch (Exception e) {
                        runOnUiThread(() -> Toast.makeText(this, e.getMessage(), Toast.LENGTH_LONG).show());
                    }
                })).show();
        if (!post.read) Api.IO.execute(() -> {
            try {
                Api.request("PATCH", "/api_root/Post/" + post.id + "/", "{\"read\": true}");
                runOnUiThread(() -> onClickDownload(null));
            } catch (Exception ignored) {
            }
        });
    }

    public void onClickEdges(View view) {
        List<Integer> ids = new ArrayList<>(edges.keySet());
        String[] items = new String[ids.size() + 1];
        items[0] = "전체 Edge";
        for (int i = 0; i < ids.size(); i++) items[i + 1] = edges.get(ids.get(i));
        new AlertDialog.Builder(this).setTitle("Edge").setItems(items, (d, w) -> {
            edgeFilter = w == 0 ? null : ids.get(w - 1);
            onClickDownload(null);
            if (edgeFilter != null) new AlertDialog.Builder(this).setTitle(items[w])
                    .setPositiveButton("원격 접속", (d2, w2) -> live(edgeFilter)).setNegativeButton("닫기", null).show();
        }).show();
    }

    private void live(int edge) {
        startActivity(new Intent(this, LiveActivity.class).putExtra("edge", edge).putExtra("name", edgeNames.get(edge)));
    }

    private static int seconds(JSONObject recording, String time) {
        return (int) Duration.between(OffsetDateTime.parse(recording.optString("started")), OffsetDateTime.parse(time)).getSeconds();
    }

    private void play(JSONObject recording, int start) {
        List<String> labels = new ArrayList<>();
        List<Integer> offsets = new ArrayList<>();
        OffsetDateTime from = OffsetDateTime.parse(recording.optString("started")), to = OffsetDateTime.parse(recording.optString("ended"));
        for (PostItem p : allPosts) {
            OffsetDateTime at = OffsetDateTime.parse(p.created);
            if (p.edge == recording.optInt("edge") && !at.isBefore(from) && !at.isAfter(to)) {
                labels.add(p.created.substring(11, 19) + " " + p.title);
                offsets.add(seconds(recording, p.created));
            }
        }
        startActivity(new Intent(this, PlayerActivity.class)
                .putExtra("url", recording.optString("url"))
                .putExtra("start", start)
                .putExtra("labels", labels.toArray(new String[0]))
                .putExtra("offsets", offsets.stream().mapToInt(Integer::intValue).toArray()));
    }

    public void onClickRecordings(View view) {
        Api.IO.execute(() -> {
            try {
                JSONArray list = new JSONArray(Api.request("GET", query("/api_root/Recording/", "date", recordingDate), null));
                String[] items = new String[list.length()];
                for (int i = 0; i < list.length(); i++) {
                    JSONObject r = list.getJSONObject(i);
                    items[i] = edgeNames.get(r.getInt("edge")) + ", " + r.getString("started").substring(0, 19).replace('T', ' ');
                }
                runOnUiThread(() -> new AlertDialog.Builder(this).setTitle(recordingDate == null ? "녹화" : "녹화 " + recordingDate)
                        .setItems(items, (d, w) -> play(list.optJSONObject(w), 0))
                        .setNeutralButton("날짜 선택", (d, w) -> new DatePickerDialog(this, (p, y, m, day) -> {
                            recordingDate = String.format("%04d-%02d-%02d", y, m + 1, day);
                            onClickRecordings(null);
                        }, LocalDate.now().getYear(), LocalDate.now().getMonthValue() - 1, LocalDate.now().getDayOfMonth()).show())
                        .setNegativeButton("전체 날짜", (d, w) -> {
                            recordingDate = null;
                            onClickRecordings(null);
                        }).show());
            } catch (Exception e) {
                runOnUiThread(() -> Toast.makeText(this, e.getMessage(), Toast.LENGTH_LONG).show());
            }
        });
    }

    private String query(String path, String key, String value) {
        Uri.Builder b = Uri.parse(path).buildUpon();
        if (edgeFilter != null) b.appendQueryParameter("edge", edgeFilter.toString());
        if (value != null) b.appendQueryParameter(key, value);
        return b.toString();
    }

    public void onClickSearch(View view) {
        EditText input = new EditText(this);
        input.setHint("탐지 클래스");
        input.setText(labelFilter);
        new AlertDialog.Builder(this).setTitle("검색").setView(input)
                .setPositiveButton("검색", (d, w) -> {
                    String text = input.getText().toString().trim();
                    labelFilter = text.isEmpty() ? null : text;
                    onClickDownload(null);
                }).setNegativeButton("취소", null).show();
    }
}
