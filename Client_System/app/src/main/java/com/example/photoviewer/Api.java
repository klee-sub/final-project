package com.example.photoviewer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class Api {
    static final ExecutorService IO = Executors.newCachedThreadPool();
    static String token;

    static final class HttpError extends IOException {
        final int code;
        HttpError(int code) { super("서버 응답 " + code); this.code = code; }
    }

    static HttpURLConnection open(String path) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(path.startsWith("http") ? path : BuildConfig.SERVER_URL + path).openConnection();
        if (token != null) c.setRequestProperty("Authorization", "Token " + token);
        return c;
    }

    static byte[] bytes(HttpURLConnection c) throws IOException {
        if (c.getResponseCode() >= 400) throw new HttpError(c.getResponseCode());
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            in.transferTo(out);
            return out.toByteArray();
        }
    }

    static String request(String method, String path, String json) throws IOException {
        HttpURLConnection c = open(path);
        c.setRequestMethod(method);
        if (json != null) {
            c.setDoOutput(true);
            c.setRequestProperty("Content-Type", "application/json");
            try (OutputStream o = c.getOutputStream()) { o.write(json.getBytes(StandardCharsets.UTF_8)); }
        }
        return new String(bytes(c), StandardCharsets.UTF_8);
    }
}
