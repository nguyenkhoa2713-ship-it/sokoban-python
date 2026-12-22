"""Trang quản trị."""
import time
from functools import (wraps)
from flask import (Blueprint, current_app, jsonify, redirect, request, session)
from database import (db)
from core import (admin_user, err)
from routes.maps import (drop_map)

bp = Blueprint("admin", __name__)


# ---------- trang quản trị ----------
def admin_only(f):
    @wraps(f)
    def wrapper(*a, **k):
        return f(*a, **k) if admin_user() else err("Cần quyền quản trị", 403)
    return wrapper


def audit(action, detail):
    """Ghi nhật ký thao tác quản trị; gọi bên trong khối `with db()` của thao tác đó."""
    db().execute("INSERT INTO audit(admin,action,detail,at) VALUES(?,?,?,?)",
                 (session["name"], action, detail, time.time()))


@bp.get("/admin")
def admin_page():
    return current_app.send_static_file("admin.html") if admin_user() else redirect("/")


@bp.get("/api/admin/users")
@admin_only
def admin_users():
    q = request.args.get("q", "").strip()[:20]
    rows = db().execute(
        "SELECT id, name, created, banned, admin,"
        " (SELECT COUNT(*) FROM runs WHERE user_id=users.id AND won=1) wins,"
        " (SELECT COUNT(*) FROM maps WHERE user_id=users.id) maps"
        " FROM users WHERE ?='' OR instr(lower(name), lower(?))>0 ORDER BY id DESC LIMIT 100", (q, q))
    return jsonify([dict(r) for r in rows])


@bp.post("/api/admin/users/<int(max=9223372036854775807):uid>/ban")
@admin_only
def admin_ban(uid):
    ban = bool((request.get_json(silent=True) or {}).get("banned"))
    u = db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        return err("Không có tài khoản này", 404)
    if u["admin"]:
        return err("Không khóa được quản trị viên", 403)
    with db():   # tăng ver để mọi phiên đang mở của người này bị đăng xuất
        db().execute("UPDATE users SET banned=?, ver=ver+1 WHERE id=?", (int(ban), uid))
        audit("khóa tài khoản" if ban else "mở khóa tài khoản", u["name"])
    return jsonify(ok=True)


@bp.post("/api/admin/users/<int(max=9223372036854775807):uid>/purge")
@admin_only
def admin_purge(uid):
    u = db().execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        return err("Không có tài khoản này", 404)
    with db():
        n = db().execute("DELETE FROM runs WHERE user_id=?", (uid,)).rowcount
        audit("xóa mọi ván", f"{u['name']} ({n} ván)")
    return jsonify(deleted=n)


@bp.get("/api/admin/runs")
@admin_only
def admin_runs():
    who, key = request.args.get("user", "").strip()[:20], request.args.get("key", "").strip()[:60]
    # "fast": bước trên giây cao nhất lên đầu, nơi thường có bot hoặc tool giải ngoài
    order = "r.moves*1.0/MAX(r.seconds, 0.1) DESC" if request.args.get("sort") == "fast" else "r.id DESC"
    rows = db().execute(
        "SELECT r.id, u.name, r.level_key, r.moves, r.seconds, r.stars, r.assisted, r.fast, r.started"
        " FROM runs r JOIN users u ON u.id=r.user_id WHERE r.won=1"
        " AND (?='' OR instr(lower(u.name), lower(?))>0) AND (?='' OR r.level_key=?)"
        f" ORDER BY {order} LIMIT 50", (who, who, key, key))
    return jsonify([dict(r) for r in rows])


@bp.post("/api/admin/runs/<int(max=9223372036854775807):rid>/delete")
@admin_only
def admin_delete_run(rid):
    r = db().execute("SELECT r.level_key, r.moves, u.name FROM runs r JOIN users u ON u.id=r.user_id "
                     "WHERE r.id=?", (rid,)).fetchone()
    if not r:
        return err("Không có ván này", 404)
    with db():
        db().execute("DELETE FROM runs WHERE id=?", (rid,))
        audit("xóa ván", f"{r['name']}, {r['level_key']}, {r['moves']} bước")
    return jsonify(ok=True)


@bp.get("/api/admin/maps")
@admin_only
def admin_maps():
    rows = db().execute(
        "SELECT maps.id, maps.name, users.name author, hidden,"
        " (SELECT COUNT(*) FROM reports WHERE map_id=maps.id) reports,"
        " (SELECT COUNT(*) FROM runs WHERE level_key='custom:' || maps.id AND won=1) wins"
        " FROM maps JOIN users ON users.id=user_id ORDER BY reports DESC, maps.id DESC LIMIT 200")
    return jsonify([dict(r) for r in rows])


@bp.post("/api/admin/maps/<int(max=9223372036854775807):num>/delete")
@admin_only
def admin_delete_map(num):
    m = db().execute("SELECT maps.name, users.name author FROM maps JOIN users ON users.id=user_id "
                     "WHERE maps.id=?", (num,)).fetchone()
    if not m:
        return err("Không có map này", 404)
    with db():
        drop_map(num)
        audit("xóa map", f"#{num} \"{m['name']}\" của {m['author']}")
    return jsonify(ok=True)


@bp.post("/api/admin/maps/<int(max=9223372036854775807):num>/hide")
@admin_only
def admin_hide_map(num):
    hide = bool((request.get_json(silent=True) or {}).get("hidden"))
    m = db().execute("SELECT name FROM maps WHERE id=?", (num,)).fetchone()
    if not m:
        return err("Không có map này", 404)
    with db():
        # hiện lại = đã duyệt: xóa báo cáo cũ và không tự ẩn nữa
        db().execute("UPDATE maps SET hidden=?, approved=? WHERE id=?", (int(hide), int(not hide), num))
        if not hide:
            db().execute("DELETE FROM reports WHERE map_id=?", (num,))
        audit("ẩn map" if hide else "khôi phục map", f"#{num} \"{m['name']}\"")
    return jsonify(ok=True)


@bp.get("/api/admin/audit")
@admin_only
def admin_audit():
    rows = db().execute("SELECT admin, action, detail, at FROM audit ORDER BY id DESC LIMIT 30")
    return jsonify([dict(r) for r in rows])
