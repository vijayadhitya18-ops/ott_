from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3, os
from werkzeug.utils import secure_filename

app = Flask(__name__)
CORS(app)

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "movies.db")
VIDEO_DIR = os.path.join(BASE, "uploads", "videos")
POSTER_DIR = os.path.join(BASE, "uploads", "posters")

os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(POSTER_DIR, exist_ok=True)

def get_db():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS movies(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        poster TEXT,
        video TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS series(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        poster TEXT,
        description TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS episodes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        series_id INTEGER,
        season_no INTEGER,
        episode_no INTEGER,
        title TEXT,
        video TEXT,
        FOREIGN KEY(series_id) REFERENCES series(id)
    )
    """)

    conn.commit()
    conn.close()

init_db()

@app.route("/")
def home():
    return "Backend Running"

# ---------- AUTH ----------
@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, password)
        )
        conn.commit()
        conn.close()
        return jsonify({"msg": "Signup successful"})
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists"}), 400

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")

    if username == "admin" and password == "admin":
        return jsonify({"msg": "Admin login successful", "role": "admin"})

    conn = get_db()
    c = conn.cursor()
    c.execute(
        "SELECT * FROM users WHERE username=? AND password=?",
        (username, password)
    )
    user = c.fetchone()
    conn.close()

    if user:
        return jsonify({"msg": "Login successful", "role": "user"})
    else:
        return jsonify({"error": "Invalid username or password"}), 401

# ---------- MOVIES ----------
@app.route("/upload", methods=["POST"])
def upload():
    title = request.form.get("title")
    video = request.files.get("video")
    poster = request.files.get("poster")

    if not title or not video or not poster:
        return jsonify({"error": "Title, poster and video required"}), 400

    video_name = secure_filename(video.filename)
    poster_name = secure_filename(poster.filename)

    video.save(os.path.join(VIDEO_DIR, video_name))
    poster.save(os.path.join(POSTER_DIR, poster_name))

    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO movies (title, poster, video) VALUES (?, ?, ?)",
        (title, poster_name, video_name)
    )
    conn.commit()
    conn.close()

    return jsonify({"msg": "Movie uploaded successfully"})

@app.route("/movies")
def movies():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM movies ORDER BY id DESC")
    data = c.fetchall()
    conn.close()

    return jsonify([{
        "id": m[0],
        "title": m[1],
        "poster": f"http://127.0.0.1:5000/poster/{m[2]}",
        "video": f"http://127.0.0.1:5000/video/{m[3]}"
    } for m in data])

@app.route("/delete/<int:movie_id>", methods=["DELETE"])
def delete_movie(movie_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM movies WHERE id=?", (movie_id,))
    movie = c.fetchone()

    if not movie:
        conn.close()
        return jsonify({"error": "Movie not found"}), 404

    poster_path = os.path.join(POSTER_DIR, movie[2])
    video_path = os.path.join(VIDEO_DIR, movie[3])

    if os.path.exists(poster_path):
        os.remove(poster_path)
    if os.path.exists(video_path):
        os.remove(video_path)

    c.execute("DELETE FROM movies WHERE id=?", (movie_id,))
    conn.commit()
    conn.close()

    return jsonify({"message": "Deleted successfully"})

# ---------- SERIES ----------
@app.route("/upload-series", methods=["POST"])
def upload_series():
    title = request.form.get("title")
    description = request.form.get("description", "")
    poster = request.files.get("poster")

    if not title or not poster:
        return jsonify({"error": "Title and poster required"}), 400

    poster_name = secure_filename(poster.filename)
    poster.save(os.path.join(POSTER_DIR, poster_name))

    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO series (title, poster, description) VALUES (?, ?, ?)",
        (title, poster_name, description)
    )
    conn.commit()
    conn.close()

    return jsonify({"msg": "Series uploaded successfully"})

@app.route("/upload-episode", methods=["POST"])
def upload_episode():
    series_id = request.form.get("series_id")
    season_no = request.form.get("season_no")
    episode_no = request.form.get("episode_no")
    title = request.form.get("title")
    video = request.files.get("video")

    if not series_id or not season_no or not episode_no or not title or not video:
        return jsonify({"error": "All episode fields are required"}), 400

    video_name = secure_filename(video.filename)
    video.save(os.path.join(VIDEO_DIR, video_name))

    conn = get_db()
    c = conn.cursor()
    c.execute("""
        INSERT INTO episodes (series_id, season_no, episode_no, title, video)
        VALUES (?, ?, ?, ?, ?)
    """, (series_id, season_no, episode_no, title, video_name))
    conn.commit()
    conn.close()

    return jsonify({"msg": "Episode uploaded successfully"})

@app.route("/series", methods=["GET"])
def get_series():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM series ORDER BY id DESC")
    data = c.fetchall()
    conn.close()

    return jsonify([{
        "id": s[0],
        "title": s[1],
        "poster": f"http://127.0.0.1:5000/poster/{s[2]}",
        "description": s[3]
    } for s in data])

@app.route("/series/<int:series_id>", methods=["GET"])
def get_series_details(series_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM series WHERE id = ?", (series_id,))
    s = c.fetchone()

    if not s:
        conn.close()
        return jsonify({"error": "Series not found"}), 404

    c.execute("""
        SELECT id, season_no, episode_no, title, video
        FROM episodes
        WHERE series_id = ?
        ORDER BY season_no, episode_no
    """, (series_id,))
    episodes = c.fetchall()
    conn.close()

    return jsonify({
        "id": s[0],
        "title": s[1],
        "poster": f"http://127.0.0.1:5000/poster/{s[2]}",
        "description": s[3],
        "episodes": [{
            "id": e[0],
            "season_no": e[1],
            "episode_no": e[2],
            "title": e[3],
            "video": f"http://127.0.0.1:5000/video/{e[4]}"
        } for e in episodes]
    })

@app.route("/delete-series/<int:series_id>", methods=["DELETE"])
def delete_series(series_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM series WHERE id=?", (series_id,))
    s = c.fetchone()
    if not s:
        conn.close()
        return jsonify({"error": "Series not found"}), 404

    c.execute("SELECT * FROM episodes WHERE series_id=?", (series_id,))
    episodes = c.fetchall()

    poster_path = os.path.join(POSTER_DIR, s[2])
    if os.path.exists(poster_path):
        os.remove(poster_path)

    for ep in episodes:
        video_path = os.path.join(VIDEO_DIR, ep[5])
        if os.path.exists(video_path):
            os.remove(video_path)

    c.execute("DELETE FROM episodes WHERE series_id=?", (series_id,))
    c.execute("DELETE FROM series WHERE id=?", (series_id,))
    conn.commit()
    conn.close()

    return jsonify({"message": "Series deleted successfully"})

# ---------- FILE SERVE ----------
@app.route("/video/<path:filename>")
def video(filename):
    return send_from_directory(VIDEO_DIR, filename)

@app.route("/poster/<path:filename>")
def poster(filename):
    return send_from_directory(POSTER_DIR, filename)

if __name__ == "__main__":
    import os
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))