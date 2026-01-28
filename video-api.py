import os
import bcrypt
import jwt
from datetime import datetime
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from pymongo import MongoClient
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from bson import ObjectId
from config import Config

# -------------------------------------------------
# App & Config
# -------------------------------------------------
load_dotenv()

app = Flask(__name__)
app.config.from_object(Config)

jwt_manager = JWTManager(app)

# -------------------------------------------------
# MongoDB Connection
# -------------------------------------------------
try:
    client = MongoClient(app.config["MONGO_URI"])
    client.admin.command("ping")
    print("✅ MongoDB Connected Successfully")
except Exception as e:
    print("❌ MongoDB Connection Failed:", e)
    exit(1)

db = client["video_app_db"]
users_collection = db["users"]
videos_collection = db["videos"]

# -------------------------------------------------
# Seed Videos (RUNS ONLY ONCE)
# -------------------------------------------------
def seed_videos():
    if videos_collection.count_documents({}) == 0:
        videos_collection.insert_many([
            {
                "title": "How Startups Fail",
                "description": "Lessons from real founders",
                "youtube_id": "abc123xyz",
                "thumbnail_url": "https://img.youtube.com/vi/abc123xyz/0.jpg",
                "is_active": True
            },
            {
                "title": "How to Build Products",
                "description": "Thinking like an engineer",
                "youtube_id": "def456uvw",
                "thumbnail_url": "https://img.youtube.com/vi/def456uvw/0.jpg",
                "is_active": True
            }
        ])
        print("✅ Videos seeded")

seed_videos()

# -------------------------------------------------
# Helpers
# -------------------------------------------------
def generate_playback_token(video_id):
    payload = {
        "video_id": str(video_id),
        "type": "playback"
    }

    token = jwt.encode(
        payload,
        app.config["JWT_SECRET_KEY"],
        algorithm="HS256"
    )

    return token

# -------------------------------------------------
# Routes
# -------------------------------------------------
@app.route("/")
def home():
    return "Backend is running 🚀"

# ---------------- AUTH ----------------
@app.route("/auth/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    if users_collection.find_one({"email": email}):
        return jsonify({"error": "User already exists"}), 400

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    )

    user = {
        "name": name,
        "email": email,
        "password_hash": password_hash,
        "created_at": datetime.utcnow()
    }

    users_collection.insert_one(user)

    return jsonify({"message": "User registered successfully"}), 201


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400

    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    user = users_collection.find_one({"email": email})
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"]):
        return jsonify({"error": "Invalid credentials"}), 401

    access_token = create_access_token(identity=str(user["_id"]))

    return jsonify({"access_token": access_token}), 200


@app.route("/auth/me", methods=["GET"])
@jwt_required()
def get_me():
    user_id = get_jwt_identity()

    user = users_collection.find_one(
        {"_id": ObjectId(user_id)},
        {"password_hash": 0}
    )

    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"]
    }), 200

# ---------------- DASHBOARD ----------------
@app.route("/dashboard_v2", methods=["GET"])

@jwt_required()
def dashboard():
    videos = videos_collection.find(
        {"is_active": True},
        {"youtube_id": 0}
    ).limit(2)

    response = []

    for video in videos:
        response.append({
            "id": str(video["_id"]),
            "title": video["title"],
            "description": video["description"],
            "thumbnail_url": video["thumbnail_url"],
            "playback_token": generate_playback_token(video["_id"])
        })

    return jsonify(response), 200

# ---------------- STREAM ----------------
@app.route("/video/<video_id>/stream", methods=["GET"])
def stream_video(video_id):
    token = request.args.get("token")

    if not token:
        return jsonify({"error": "Missing playback token"}), 401

    try:
        decoded = jwt.decode(
            token,
            app.config["JWT_SECRET_KEY"],
            algorithms=["HS256"]
        )
    except jwt.InvalidTokenError:
        return jsonify({"error": "Invalid playback token"}), 401

    if decoded.get("video_id") != video_id:
        return jsonify({"error": "Token mismatch"}), 403

    video = videos_collection.find_one({"_id": ObjectId(video_id)})

    if not video or not video.get("is_active"):
        return jsonify({"error": "Video not found"}), 404

    embed_url = f"https://www.youtube.com/embed/{video['youtube_id']}"

    return jsonify({"stream_url": embed_url}), 200

# -------------------------------------------------
# Run App
# -------------------------------------------------
if __name__ == "__main__":
    app.run(debug=False)
