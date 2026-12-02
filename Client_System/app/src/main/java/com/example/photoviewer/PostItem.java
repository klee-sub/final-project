package com.example.photoviewer;

import android.graphics.Bitmap;

public class PostItem {
    public final int id, edge;
    public final Bitmap image;
    public final String title, text, created;
    public final boolean read;
    public PostItem(int id, int edge, Bitmap image, String title, String text, String created, boolean read) {
        this.id = id; this.edge = edge; this.image = image; this.title = title; this.text = text; this.created = created; this.read = read;
    }
}
