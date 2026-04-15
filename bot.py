import os
import json
import re
import subprocess
import psutil
import socket
import sys
import hashlib
import secrets
import time
from datetime import datetime, timedelta
from flask import Flask, send_from_directory, request, jsonify, session, redirect, url_for, make_response

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_DIR = os.path.join(BASE_DIR, "USERS")
os.makedirs(USERS_DIR, exist_ok=True)

app = Flask(__name__, static_folder=BASE_DIR)
app.secret_key = secrets.token_hex(32)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)

running_procs = {}
USERS_FILE = os.path.join(BASE_DIR, "users.json")
REMEMBER_TOKENS_FILE = os.path.join(BASE_DIR, "remember_tokens.json")

ADMIN_USERNAME = "ZAEM"
ADMIN_PASSWORD = "zaem2025"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def init_users_db():
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            admin_data = {ADMIN_USERNAME: {"password": hash_password(ADMIN_PASSWORD), "created_at": datetime.now().isoformat(), "last_login": None, "is_admin": True}}
            json.dump(admin_data, f, indent=2)

def authenticate_user(username, password):
    init_users_db()
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        users = json.load(f)
    if username not in users:
        return False, "المستخدم غير موجود"
    if users[username]["password"] != hash_password(password):
        return False, "كلمة المرور غير صحيحة"
    return True, "تم تسجيل الدخول بنجاح"

def is_admin(username):
    init_users_db()
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        users = json.load(f)
    return users.get(username, {}).get("is_admin", False)

@app.route("/")
def home():
    if 'username' not in session:
        return redirect(url_for('login_page'))
    if is_admin(session['username']):
        return send_from_directory(BASE_DIR, "admin_panel.html")
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/login")
def login_page():
    if 'username' in session:
        return redirect(url_for('home'))
    return send_from_directory(BASE_DIR, "login.html")

@app.route("/admin")
def admin_panel():
    if 'username' not in session or not is_admin(session['username']):
        return redirect(url_for('login_page'))
    return send_from_directory(BASE_DIR, "admin_panel.html")

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    success, message = authenticate_user(username, password)
    if success:
        session['username'] = username
        return jsonify({"success": True, "redirect": "/admin" if is_admin(username) else "/", "is_admin": is_admin(username)})
    return jsonify({"success": False, "message": message})

@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.pop('username', None)
    return jsonify({"success": True})

@app.route("/api/current_user")
def api_current_user():
    if 'username' in session:
        return jsonify({"success": True, "username": session['username'], "is_admin": is_admin(session['username'])})
    return jsonify({"success": False})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)