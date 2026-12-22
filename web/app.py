"""Sokoban web: Flask + SQLite, dùng lại logic game Python. Chạy: python web/app.py"""
import datetime
import os
import secrets
import sys
from flask import (Flask, jsonify, request, session)
from werkzeug.middleware.proxy_fix import (ProxyFix)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from levelgen import (DIFFICULTY)   # noqa: E402
from levels import (CLASSIC)   # noqa: E402
from database import (close, db, init_db)   # noqa: E402
from core import (admin_user, err)   # noqa: E402
from routes import (BLUEPRINTS)   # noqa: E402


def secret_key(folder):
    path = os.path.join(folder, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    with open(path) as f:
        return f.read()


def create_app(data_dir=None):
    data_dir = data_dir or os.path.join(HERE, "data")
    os.makedirs(data_dir, exist_ok=True)
    db_path = os.path.join(data_dir, "sokoban.db")
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.update(SECRET_KEY=secret_key(data_dir), MAX_CONTENT_LENGTH=64_000,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1")
    if os.environ.get("PROXY") == "1":   # sau proxy: lấy đúng IP người chơi để giới hạn đăng nhập
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    init_db(db_path)
    app.config["DB"] = db_path
    app.extensions["tries"] = {}
    app.teardown_appcontext(close)

    @app.before_request
    def guard():
        # chỉ nhận JSON cho POST: chặn form giả mạo từ trang khác (CSRF)
        if request.method == "POST" and not request.is_json:
            return err("Yêu cầu không hợp lệ", 415)
        if request.method == "POST" and not isinstance(request.get_json(silent=True), dict):
            return err("Yêu cầu không hợp lệ")
        # đổi mật khẩu làm tăng ver: phiên ở thiết bị khác bị đăng xuất
        if "uid" in session:
            u = db().execute("SELECT ver, banned FROM users WHERE id=?", (session["uid"],)).fetchone()
            if not u or u["banned"] or u["ver"] != session.get("ver", 0):
                session.clear()

    @app.after_request
    def headers(r):
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; frame-ancestors 'none'")
        r.headers["X-Content-Type-Options"] = "nosniff"
        return r

    @app.get("/favicon.ico")
    def favicon():
        return app.send_static_file("favicon.svg")

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/config")
    def config():
        return jsonify(classic=[n for n, _ in CLASSIC], diffs=list(DIFFICULTY), user=session.get("name"),
                       gen_keys={d: f"gen:{b}:{e}" for d, (b, e) in DIFFICULTY.items()},
                       today=datetime.date.today().isoformat(), admin=bool(admin_user()))

    for bp in BLUEPRINTS:
        app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)))
