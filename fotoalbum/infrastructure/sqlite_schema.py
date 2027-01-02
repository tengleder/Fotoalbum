"""SQLite schema DDL for catalog, albums, settings, faces, and metadata."""

from __future__ import annotations

SCHEMA_SQL: str = """
CREATE TABLE IF NOT EXISTS source_folders (
    path TEXT PRIMARY KEY,
    recursive INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS pictures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    file_name TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    taken_at TEXT NOT NULL,
    date_source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pictures_taken_at
    ON pictures (taken_at, path);
CREATE TABLE IF NOT EXISTS albums (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS album_pictures (
    album_id INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    picture_id INTEGER NOT NULL REFERENCES pictures(id) ON DELETE CASCADE,
    added_at TEXT NOT NULL,
    PRIMARY KEY (album_id, picture_id)
);
CREATE INDEX IF NOT EXISTS idx_album_pictures_picture
    ON album_pictures (picture_id);
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS picture_face_scans (
    picture_id INTEGER PRIMARY KEY REFERENCES pictures(id) ON DELETE CASCADE,
    mtime_ns INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS picture_faces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    picture_id INTEGER NOT NULL REFERENCES pictures(id) ON DELETE CASCADE,
    confidence REAL NOT NULL,
    rel_width REAL NOT NULL,
    rel_height REAL NOT NULL,
    rel_area REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_picture_faces_picture
    ON picture_faces (picture_id);
CREATE TABLE IF NOT EXISTS picture_metadata (
    picture_id INTEGER PRIMARY KEY REFERENCES pictures(id) ON DELETE CASCADE,
    rotation_deg INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);
"""
"""Idempotent DDL initializing catalog, album, settings, face, and metadata tables."""
