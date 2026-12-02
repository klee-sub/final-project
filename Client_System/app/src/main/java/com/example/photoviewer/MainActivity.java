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
import java.util.ArrayList;
import java.util.List;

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
                JSONArray posts = new JSONArray(Api.request("GET", "/api_root/Post/", null));
                List<PostItem> result = new ArrayList<>();
                for (int i = 0; i < posts.length(); i++) {
                    JSONObject p = posts.getJSONObject(i);
                    byte[] image = Api.bytes(Api.open(p.getString("image")));
                    result.add(new PostItem(p.getInt("id"), BitmapFactory.decodeByteArray(image, 0, image.length), p.getString("title"), p.getString("text")));
                }
                runOnUiThread(() -> {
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
        textView.setText("게시물 " + allPosts.size() + "개");
        if (adapter == null) {
            adapter = new ImageAdapter(allPosts);
            RecyclerView r = findViewById(R.id.recyclerView);
            r.setLayoutManager(new LinearLayoutManager(MainActivity.this));
            r.setAdapter(adapter);
        } else {
            adapter.update(allPosts);
        }
    }
}
