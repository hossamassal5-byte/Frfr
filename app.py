import os
import json
import hashlib
import secrets
import time
import threading
import subprocess
import shutil
import socket
import re
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, session, redirect, url_for, send_from_directory

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_DIR = os.path.join(BASE_DIR, "USERS")
os.makedirs(USERS_DIR, exist_ok=True)

# ========== بيانات المسؤول ==========
ADMIN_USERNAME = "ZAEM"
ADMIN_PASSWORD = "zaem2025"
DEVELOPER_LINK = "https://t.me/zaem_live0"
CHANNEL_LINK = "https://t.me/d_svx"

# ========== الخطط بالجنيه المصري ==========
PLANS = {
    "free": {"name": "🎁 مجاني", "price": 0, "days": 7, "max_servers": 1, "storage": 100, "ram": 256, "cpu": 0.5, "languages": ["python"]},
    "basic": {"name": "🥉 Basic", "price": 50, "days": 30, "max_servers": 3, "storage": 500, "ram": 512, "cpu": 0.7, "languages": ["python", "nodejs", "html"]},
    "pro": {"name": "🥈 Pro", "price": 100, "days": 90, "max_servers": 10, "storage": 2048, "ram": 1024, "cpu": 1.0, "languages": ["python", "nodejs", "html", "go"]},
    "premium": {"name": "👑 Premium", "price": 200, "days": 365, "max_servers": 999, "storage": 10240, "ram": 4096, "cpu": 2.0, "languages": ["python", "nodejs", "html", "go", "java", "php"]}
}

# ========== قاعدة البيانات ==========
DB_FILE = os.path.join(BASE_DIR, "db.json")

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    admin_hash = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest()
    return {
        "users": {ADMIN_USERNAME: {
            "password": admin_hash,
            "is_admin": True,
            "plan": "premium",
            "expiry": str(datetime.now() + timedelta(days=3650)),
            "max_servers": 999,
            "created_at": str(datetime.now())
        }},
        "servers": {},
        "banned": [],
        "logs": []
    }

def save_db():
    with open(DB_FILE, 'w') as f:
        json.dump(db, f, indent=2)

db = load_db()

# ========== دوال مساعدة ==========
def is_admin(username):
    return username == ADMIN_USERNAME

def is_banned(username):
    return username in db.get("banned", [])

def hash_password(pwd):
    return hashlib.sha256(pwd.encode()).hexdigest()

def get_free_port():
    used = [s.get("port") for s in db["servers"].values() if s.get("port")]
    for port in range(8100, 9100):
        if port not in used:
            try:
                sock = socket.socket()
                sock.settimeout(0.5)
                result = sock.connect_ex(('127.0.0.1', port))
                sock.close()
                if result != 0:
                    return port
            except:
                return port
    return 8100

def get_public_ip():
    try:
        import requests
        return requests.get('https://api.ipify.org', timeout=3).text
    except:
        return "185.xxx.xxx.xxx"

# ========== إدارة العمليات ==========
def start_server_process(folder):
    srv = db["servers"].get(folder)
    if not srv:
        return False
    
    lang = srv.get("language", "python")
    startup_file = srv.get("startup_file", "")
    
    if not startup_file:
        if lang == "python":
            py_files = [f for f in os.listdir(srv["path"]) if f.endswith('.py') and f not in ['out.log']]
            startup_file = py_files[0] if py_files else ""
        elif lang == "nodejs":
            if os.path.exists(os.path.join(srv["path"], "index.js")):
                startup_file = "index.js"
            elif os.path.exists(os.path.join(srv["path"], "app.js")):
                startup_file = "app.js"
        elif lang == "html":
            startup_file = "index.html"
    
    if not startup_file:
        return False
    
    file_path = os.path.join(srv["path"], startup_file)
    if not os.path.exists(file_path):
        return False
    
    port = srv.get("port")
    if not port:
        port = get_free_port()
        srv["port"] = port
        save_db()
    
    log_path = os.path.join(srv["path"], "out.log")
    log_file = open(log_path, "a", encoding='utf-8')
    log_file.write(f"\n{'='*50}\n🚀 بدء التشغيل - {datetime.now()}\n📁 {startup_file}\n🔌 المنفذ: {port}\n{'='*50}\n")
    log_file.flush()
    
    try:
        if lang == "python":
            cmd = ["python3", "-u", startup_file]
        elif lang == "nodejs":
            cmd = ["node", startup_file]
        elif lang == "html":
            cmd = ["python3", "-m", "http.server", str(port)]
        else:
            cmd = ["python3", "-u", startup_file]
        
        env = os.environ.copy()
        env["PORT"] = str(port)
        
        proc = subprocess.Popen(
            cmd,
            cwd=srv["path"],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env
        )
        srv["status"] = "Running"
        srv["pid"] = proc.pid
        srv["start_time"] = time.time()
        save_db()
        return True
    except Exception as e:
        log_file.write(f"\n❌ خطأ: {str(e)}")
        log_file.close()
        return False

def stop_server_process(folder):
    srv = db["servers"].get(folder)
    if not srv:
        return
    if srv.get("pid"):
        try:
            p = psutil.Process(srv["pid"])
            for child in p.children(recursive=True):
                child.kill()
            p.kill()
        except:
            pass
    srv["status"] = "Stopped"
    srv["pid"] = None
    save_db()

# ========== المسارات ==========
@app.route('/')
def home():
    if 'username' not in session:
        return redirect('/login')
    if is_admin(session['username']):
        return redirect('/admin')
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/login')
def login_page():
    if 'username' in session:
        return redirect('/')
    return send_from_directory(BASE_DIR, 'login.html')

@app.route('/admin')
def admin_panel():
    if 'username' not in session or not is_admin(session['username']):
        return redirect('/login')
    return send_from_directory(BASE_DIR, 'admin_panel.html')

# ========== API المصادقة ==========
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    
    if not username or not password:
        return jsonify({"success": False, "message": "جميع الحقول مطلوبة"})
    if len(username) < 3:
        return jsonify({"success": False, "message": "اسم المستخدم 3 أحرف على الأقل"})
    if len(password) < 4:
        return jsonify({"success": False, "message": "كلمة المرور 4 أحرف على الأقل"})
    if username in db["users"]:
        return jsonify({"success": False, "message": "اسم المستخدم موجود"})
    if username == ADMIN_USERNAME:
        return jsonify({"success": False, "message": "لا يمكن استخدام هذا الاسم"})
    
    db["users"][username] = {
        "password": hash_password(password),
        "is_admin": False,
        "plan": "free",
        "expiry": str(datetime.now() + timedelta(days=7)),
        "max_servers": 1,
        "created_at": str(datetime.now())
    }
    save_db()
    
    user_dir = os.path.join(USERS_DIR, username)
    os.makedirs(user_dir, exist_ok=True)
    os.makedirs(os.path.join(user_dir, "SERVERS"), exist_ok=True)
    
    return jsonify({"success": True, "message": "تم إنشاء الحساب بنجاح"})

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    
    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        session.clear()
        session['username'] = username
        return jsonify({"success": True, "redirect": "/admin", "is_admin": True})
    
    user = db["users"].get(username)
    if user and user["password"] == hash_password(password):
        if is_banned(username):
            return jsonify({"success": False, "message": "تم حظر هذا الحساب"})
        session.clear()
        session['username'] = username
        return jsonify({"success": True, "redirect": "/dashboard", "is_admin": False})
    
    return jsonify({"success": False, "message": "بيانات غير صحيحة"})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({"success": True})

@app.route('/api/current_user')
def api_current_user():
    if "username" in session:
        user = db["users"].get(session["username"])
        if user:
            return jsonify({
                "success": True,
                "username": session["username"],
                "is_admin": user.get("is_admin", False),
                "plan": user.get("plan", "free")
            })
    return jsonify({"success": False})

# ========== API السيرفرات ==========
@app.route('/api/servers')
def list_servers():
    if "username" not in session:
        return jsonify({"success": False}), 401
    
    user = db["users"].get(session["username"])
    user_servers = []
    for folder, srv in db["servers"].items():
        if srv["owner"] == session["username"]:
            disk_used = 0
            if os.path.exists(srv["path"]):
                for root, dirs, files in os.walk(srv["path"]):
                    for f in files:
                        fp = os.path.join(root, f)
                        if os.path.exists(fp):
                            disk_used += os.path.getsize(fp)
            disk_used_mb = round(disk_used / (1024 * 1024), 2)
            storage_limit = srv.get("storage_limit", 100)
            disk_percent = round((disk_used_mb / storage_limit) * 100, 2) if storage_limit > 0 else 0
            
            user_servers.append({
                "folder": folder,
                "name": srv["name"],
                "status": srv.get("status", "Stopped"),
                "port": srv.get("port", "----"),
                "ip": get_public_ip(),
                "language": srv.get("language", "python"),
                "plan": srv.get("plan", "free"),
                "disk_used": disk_used_mb,
                "storage": storage_limit,
                "disk_used_percent": disk_percent,
                "cpu": srv.get("cpu_usage", 0)
            })
    
    expiry_days = 0
    if user and user.get("expiry"):
        try:
            expiry_date = datetime.fromisoformat(user["expiry"])
            expiry_days = max(0, (expiry_date - datetime.now()).days)
        except:
            expiry_days = 30
    
    return jsonify({
        "success": True,
        "servers": user_servers,
        "expiry": expiry_days,
        "max_servers": user.get("max_servers", 1) if user else 1
    })

@app.route('/api/server/create', methods=['POST'])
def create_server():
    if "username" not in session:
        return jsonify({"success": False, "message": "غير مصرح"}), 401
    
    user = db["users"].get(session["username"])
    if not user:
        return jsonify({"success": False, "message": "مستخدم غير موجود"})
    
    if is_banned(session["username"]):
        return jsonify({"success": False, "message": "تم حظر حسابك"})
    
    # التحقق من صلاحية الخطة
    if user.get("expiry"):
        expiry_date = datetime.fromisoformat(user["expiry"])
        if datetime.now() > expiry_date:
            return jsonify({"success": False, "message": "انتهت صلاحية حسابك. يرجى تجديد الاشتراك"})
    
    user_servers = [s for s in db["servers"].values() if s["owner"] == session["username"]]
    if len(user_servers) >= user.get("max_servers", 1):
        return jsonify({"success": False, "message": f"وصلت للحد الأقصى ({user['max_servers']} سيرفر)"})
    
    data = request.get_json()
    name = data.get("name", "سيرفر جديد").strip()
    plan_id = data.get("plan", "free")
    language = data.get("language", "python").lower()
    
    plan = PLANS.get(plan_id, PLANS["free"])
    if language not in plan["languages"]:
        return jsonify({"success": False, "message": f"هذه اللغة غير متاحة في خطتك"})
    
    folder = f"{session['username']}_{int(time.time())}"
    path = os.path.join(USERS_DIR, session["username"], "SERVERS", folder)
    os.makedirs(path, exist_ok=True)
    
    # إنشاء ملف افتراضي حسب اللغة
    if language == "python":
        with open(os.path.join(path, "main.py"), 'w') as f:
            f.write('print("Hello from ZAEM HOST!")\n')
    elif language == "nodejs":
        with open(os.path.join(path, "index.js"), 'w') as f:
            f.write('console.log("Hello from Node.js on ZAEM HOST!");\n')
    elif language == "html":
        with open(os.path.join(path, "index.html"), 'w') as f:
            f.write('<!DOCTYPE html><html><head><title>ZAEM HOST</title></head><body><h1>مرحباً بك في ZAEM HOST</h1></body></html>')
    
    db["servers"][folder] = {
        "owner": session["username"],
        "name": name,
        "path": path,
        "language": language,
        "plan": plan_id,
        "status": "Stopped",
        "created_at": str(datetime.now()),
        "startup_file": "main.py" if language == "python" else ("index.js" if language == "nodejs" else "index.html"),
        "storage_limit": plan["storage"],
        "ram_limit": plan["ram"],
        "cpu_limit": plan["cpu"]
    }
    save_db()
    
    return jsonify({"success": True, "message": f"✅ تم إنشاء السيرفر {name}"})

@app.route('/api/server/<folder>/<action>', methods=['POST'])
def server_action(folder, action):
    if "username" not in session:
        return jsonify({"success": False, "message": "غير مصرح"}), 401
    
    srv = db["servers"].get(folder)
    if not srv or srv["owner"] != session["username"]:
        return jsonify({"success": False, "message": "غير مصرح"})
    
    if action == "start":
        if srv.get("status") == "Running":
            return jsonify({"success": False, "message": "السيرفر يعمل بالفعل"})
        if start_server_process(folder):
            return jsonify({"success": True, "message": "✅ تم تشغيل السيرفر"})
        else:
            return jsonify({"success": False, "message": "فشل التشغيل"})
    elif action == "stop":
        stop_server_process(folder)
        return jsonify({"success": True, "message": "🛑 تم إيقاف السيرفر"})
    elif action == "restart":
        stop_server_process(folder)
        time.sleep(1)
        if start_server_process(folder):
            return jsonify({"success": True, "message": "✅ تم إعادة التشغيل"})
        else:
            return jsonify({"success": False, "message": "فشل إعادة التشغيل"})
    elif action == "delete":
        stop_server_process(folder)
        if os.path.exists(srv["path"]):
            shutil.rmtree(srv["path"])
        del db["servers"][folder]
        save_db()
        return jsonify({"success": True, "message": "🗑️ تم حذف السيرفر"})
    
    return jsonify({"success": False, "message": "إجراء غير معروف"})

# ========== API المسؤول (أزرار جديدة) ==========
@app.route('/api/admin/users')
def admin_users():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    users_list = []
    for uname, udata in db["users"].items():
        expiry_days = 0
        if udata.get("expiry"):
            try:
                expiry_date = datetime.fromisoformat(udata["expiry"])
                expiry_days = max(0, (expiry_date - datetime.now()).days)
            except:
                expiry_days = 0
        
        users_list.append({
            "username": uname,
            "is_admin": udata.get("is_admin", False),
            "plan": udata.get("plan", "free"),
            "expiry_days": expiry_days,
            "expiry_date": udata.get("expiry", ""),
            "max_servers": udata.get("max_servers", 1),
            "created_at": udata.get("created_at", ""),
            "is_banned": uname in db.get("banned", [])
        })
    return jsonify({"success": True, "users": users_list})

@app.route('/api/admin/ban-user', methods=['POST'])
def admin_ban_user():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    data = request.get_json()
    target = data.get("username", "").strip()
    
    if not target or target == ADMIN_USERNAME:
        return jsonify({"success": False, "message": "لا يمكن حظر هذا المستخدم"})
    
    if "banned" not in db:
        db["banned"] = []
    
    if target not in db["banned"]:
        db["banned"].append(target)
        save_db()
        return jsonify({"success": True, "message": f"✅ تم حظر {target}"})
    else:
        db["banned"].remove(target)
        save_db()
        return jsonify({"success": True, "message": f"✅ تم إلغاء حظر {target}"})

@app.route('/api/admin/change-password', methods=['POST'])
def admin_change_password():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    data = request.get_json()
    new_password = data.get("new_password", "").strip()
    
    if len(new_password) < 4:
        return jsonify({"success": False, "message": "كلمة المرور 4 أحرف على الأقل"})
    
    db["users"][ADMIN_USERNAME]["password"] = hash_password(new_password)
    save_db()
    return jsonify({"success": True, "message": "✅ تم تغيير كلمة مرور المسؤول"})

@app.route('/api/admin/assign-plan', methods=['POST'])
def admin_assign_plan():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    data = request.get_json()
    target = data.get("username", "").strip()
    plan_id = data.get("plan", "free")
    
    if not target or target not in db["users"]:
        return jsonify({"success": False, "message": "المستخدم غير موجود"})
    
    if target == ADMIN_USERNAME:
        return jsonify({"success": False, "message": "لا يمكن تعديل خطة المسؤول"})
    
    plan = PLANS.get(plan_id)
    if not plan:
        return jsonify({"success": False, "message": "خطة غير موجودة"})
    
    db["users"][target]["plan"] = plan_id
    db["users"][target]["max_servers"] = plan["max_servers"]
    db["users"][target]["expiry"] = str(datetime.now() + timedelta(days=plan["days"]))
    save_db()
    
    return jsonify({"success": True, "message": f"✅ تم ترقية {target} إلى خطة {plan['name']}"})

@app.route('/api/admin/extend-expiry', methods=['POST'])
def admin_extend_expiry():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    data = request.get_json()
    target = data.get("username", "").strip()
    days = int(data.get("days", 30))
    
    if not target or target not in db["users"]:
        return jsonify({"success": False, "message": "المستخدم غير موجود"})
    
    user = db["users"][target]
    current_expiry = datetime.now()
    if user.get("expiry"):
        try:
            current_expiry = datetime.fromisoformat(user["expiry"])
            if current_expiry < datetime.now():
                current_expiry = datetime.now()
        except:
            pass
    
    new_expiry = current_expiry + timedelta(days=days)
    user["expiry"] = str(new_expiry)
    save_db()
    
    return jsonify({"success": True, "message": f"✅ تم تمديد صلاحية {target} {days} يوماً"})

@app.route('/api/admin/delete-user', methods=['POST'])
def admin_delete_user():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    data = request.get_json()
    target = data.get("username", "").strip()
    
    if not target or target == ADMIN_USERNAME:
        return jsonify({"success": False, "message": "لا يمكن حذف هذا المستخدم"})
    
    if target not in db["users"]:
        return jsonify({"success": False, "message": "المستخدم غير موجود"})
    
    # حذف سيرفرات المستخدم
    to_delete = [f for f, s in db["servers"].items() if s["owner"] == target]
    for folder in to_delete:
        srv = db["servers"][folder]
        if os.path.exists(srv["path"]):
            shutil.rmtree(srv["path"])
        del db["servers"][folder]
    
    # حذف مجلد المستخدم
    user_dir = os.path.join(USERS_DIR, target)
    if os.path.exists(user_dir):
        shutil.rmtree(user_dir)
    
    del db["users"][target]
    save_db()
    
    return jsonify({"success": True, "message": f"🗑️ تم حذف المستخدم {target}"})

@app.route('/api/admin/stats')
def admin_stats():
    if "username" not in session or not is_admin(session["username"]):
        return jsonify({"success": False}), 403
    
    import psutil
    return jsonify({
        "success": True,
        "cpu": psutil.cpu_percent(),
        "ram": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage('/').percent,
        "total_users": len(db["users"]),
        "total_servers": len(db["servers"]),
        "banned_count": len(db.get("banned", []))
    })

# ========== API النظام ==========
@app.route('/api/system/metrics')
def system_metrics():
    try:
        import psutil
        return jsonify({
            "cpu": psutil.cpu_percent(),
            "memory": psutil.virtual_memory().percent,
            "disk": psutil.disk_usage('/').percent
        })
    except:
        return jsonify({"cpu": 0, "memory": 0, "disk": 0})

@app.route('/api/ping')
def ping():
    return jsonify({"status": "alive", "time": str(datetime.now())})

# ========== التشغيل ==========
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)