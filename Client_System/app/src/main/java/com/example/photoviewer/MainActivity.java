package com.example.photoviewer;

import android.app.AlertDialog;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.AsyncTask;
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
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class MainActivity extends AppCompatActivity {
    private static final String SITE_URL = "http://10.0.2.2:8000";
    private String authToken;
    private TextView textView;
    private CloadImage taskDownload;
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
        authToken = tokenStore.load();
        if (authToken != null) findViewById(R.id.btn_login).setVisibility(View.GONE);
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.main), (view, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return insets;
        });
        if (authToken == null) showLoginDialog();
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
                .setPositiveButton("로그인", (d, w) -> new LoginTask().execute(
                        user.getText().toString().trim(),
                        pass.getText().toString()))
                .show();
    }

    @Override
    protected void onDestroy() {
        pollingHandler.removeCallbacks(pollingTask);
        super.onDestroy();
    }

    public void onClickDownload(View view) {
        if (taskDownload != null && taskDownload.getStatus() == AsyncTask.Status.RUNNING) taskDownload.cancel(true);
        taskDownload = new CloadImage();
        taskDownload.execute(SITE_URL + "/api_root/Post/");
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

    private String imageUrl(String value) {
        if (value.startsWith("http://127.0.0.1") || value.startsWith("http://localhost"))
            return value.replaceFirst("http://(?:127\\.0\\.0\\.1|localhost)", SITE_URL);
        if (value.startsWith("/")) return SITE_URL + value;
        return value;
    }

    private class LoginTask extends AsyncTask<String, Void, String> {
        private String error;

        @Override
        protected String doInBackground(String... values) {
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(SITE_URL + "/api-token-auth/").openConnection();
                c.setDoOutput(true);
                c.setRequestMethod("POST");
                c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                String form = "username=" + URLEncoder.encode(values[0], "UTF-8")
                        + "&password=" + URLEncoder.encode(values[1], "UTF-8");
                try (OutputStream o = c.getOutputStream()) {
                    o.write(form.getBytes(StandardCharsets.UTF_8));
                }
                if (c.getResponseCode() != 200) {
                    error = "아이디 또는 비밀번호가 올바르지 않습니다.";
                    return null;
                }
                return new JSONObject(read(c.getInputStream())).getString("token");
            } catch (Exception e) {
                error = e.getMessage();
                return null;
            }
        }

        @Override
        protected void onPostExecute(String token) {
            if (token == null) {
                Toast.makeText(MainActivity.this, error, Toast.LENGTH_LONG).show();
                return;
            }
            authToken = token;
            tokenStore.save(token);
            findViewById(R.id.btn_login).setVisibility(View.GONE);
            startClient();
        }
    }

    private class CloadImage extends AsyncTask<String, Void, List<PostItem>> {
        private String error;
        private boolean unauthorized;

        @Override
        protected List<PostItem> doInBackground(String... urls) {
            List<PostItem> result = new ArrayList<>();
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(urls[0]).openConnection();
                addAuth(c);
                if (c.getResponseCode() != 200) {
                    unauthorized = c.getResponseCode() == 401;
                    error = "서버 응답 " + c.getResponseCode();
                    return result;
                }
                JSONArray posts = new JSONArray(read(c.getInputStream()));
                for (int i = 0; i < posts.length() && !isCancelled(); i++) {
                    JSONObject p = posts.getJSONObject(i);
                    String image = p.optString("image", "");
                    if (image.isEmpty()) continue;
                    HttpURLConnection ic = (HttpURLConnection) new URL(imageUrl(image)).openConnection();
                    addAuth(ic);
                    Bitmap b = BitmapFactory.decodeStream(ic.getInputStream());
                    if (b != null)
                        result.add(new PostItem(p.optInt("id"), b, p.optString("title"), p.optString("text")));
                    ic.disconnect();
                }
                c.disconnect();
            } catch (Exception e) {
                error = e.getMessage();
            }
            return result;
        }

        @Override
        protected void onPostExecute(List<PostItem> posts) {
            if (unauthorized) {
                authToken = null;
                tokenStore.clear();
                findViewById(R.id.btn_login).setVisibility(View.VISIBLE);
                showLoginDialog();
                return;
            }
            if (posts.isEmpty()) textView.setText(error == null ? "게시물이 없습니다." : "로드 실패: " + error);
            else {
                allPosts = posts;
                renderPosts();
            }
        }
    }

    private void addAuth(HttpURLConnection c) {
        if (authToken != null) c.setRequestProperty("Authorization", "Token " + authToken);
    }


    private String read(InputStream in) throws IOException {
        StringBuilder s = new StringBuilder();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            String l;
            while ((l = r.readLine()) != null)
                s.append(l);
        }
        return s.toString();
    }
}
