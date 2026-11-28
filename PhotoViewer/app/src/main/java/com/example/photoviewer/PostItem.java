package com.example.photoviewer;

import android.graphics.Bitmap;

public class PostItem {
    public final Bitmap image;
    public final String title;
    public final String text;
    public final int id;
    public PostItem(int id, Bitmap image, String title, String text) {
        this.id = id; this.image = image; this.title = title; this.text = text;
    }
}
