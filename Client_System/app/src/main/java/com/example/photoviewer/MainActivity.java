package com.example.photoviewer;

import android.app.AlertDialog;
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
import org.json.JSONArray;
import org.json.JSONObject;
import android.widget.ImageView;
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
    private final Map<Integer, String> edges = new HashMap<>();
    private Integer edgeFilter;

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
    }

    private void startClient() {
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
                    labels.put(e.getInt("id"), e.getString("name") + (e.getBoolean("online") ? " (온라인)" : " (오프라인)"));
                }
                JSONArray posts = new JSONArray(Api.request("GET", "/api_root/Post/" + (edgeFilter == null ? "" : "?edge=" + edgeFilter), null));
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
                .setPositiveButton("닫기", null).show();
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
        }).show();
    }
}
