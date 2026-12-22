"""Tài khoản: đăng ký, đăng nhập, mật khẩu, mã khôi phục."""
import secrets
import sqlite3
import time
import unicodedata
from flask import (Blueprint, jsonify, request, session)
from werkzeug.security import (check_password_hash, generate_password_hash)
from database import (db)
from core import (CODE_CHARS, err, locked, strike, too_many)

bp = Blueprint("auth", __name__)


def plain_code(code):
    return "".join(ch for ch in code.upper() if ch in CODE_CHARS)


def new_code(uid):
    """Cấp mã khôi phục mới (mã cũ hết hiệu lực). Database chỉ giữ bản băm; gọi trong `with db()`."""
    code = "".join(secrets.choice(CODE_CHARS) for _ in range(16))
    db().execute("UPDATE users SET recovery=? WHERE id=?", (generate_password_hash(code), uid))
    return "-".join(code[i:i + 4] for i in range(0, 16, 4))


def fold(name):
    return unicodedata.normalize("NFC", name).casefold()


def find_user(name):
    """Khớp đúng tên trước; không có thì khớp không phân biệt hoa thường (kể cả chữ có dấu)."""
    u = db().execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
    if u:
        return u
    same = [r for r in db().execute("SELECT * FROM users") if fold(r["name"]) == fold(name)]
    return same[0] if len(same) == 1 else None


@bp.post("/api/recovery")
def recovery():
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    if too_many("pw"):
        return err("Thử quá nhiều lần, đợi một phút", 429)
    d = request.get_json(silent=True) or {}
    u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    if not check_password_hash(u["pw"], str(d.get("password", ""))):
        return err("Mật khẩu hiện tại không đúng", 403)
    with db():
        return jsonify(code=new_code(u["id"]))


@bp.post("/api/recover")
def recover():
    if too_many("recover"):
        return err("Thử quá nhiều lần, đợi một phút", 429)
    d = request.get_json(silent=True) or {}
    name, new = str(d.get("name", "")).strip(), str(d.get("new", ""))
    if not 6 <= len(new) <= 100:
        return err("Mật khẩu mới cần 6–100 ký tự")
    u = find_user(name)
    if not u or not u["recovery"] or not check_password_hash(u["recovery"], plain_code(str(d.get("code", ""))[:40])):
        return err("Sai tên hoặc mã khôi phục", 403)
    with db():   # tăng ver: mọi phiên cũ bị đăng xuất
        db().execute("UPDATE users SET pw=?, ver=ver+1 WHERE id=?", (generate_password_hash(new), u["id"]))
        return jsonify(code=new_code(u["id"]))


@bp.post("/api/<any(register, login):action>")
def auth(action):
    now = time.time()
    d = request.get_json(silent=True) or {}
    name, pw = d.get("name", ""), str(d.get("password", ""))
    name = unicodedata.normalize("NFC", name.strip()) if isinstance(name, str) else ""
    if not (2 <= len(name) <= 20 and 6 <= len(pw) <= 100):
        return err("Tên 2–20 ký tự, mật khẩu từ 6 ký tự")
    ip, who = request.remote_addr, f"{request.remote_addr}|{name.lower()}"
    # đăng nhập: chỉ đếm lần SAI, theo từng (IP, tên) nên người khác chung mạng không bị vạ lây;
    # thêm trần rộng theo IP để chặn dò mật khẩu hàng loạt. Đăng ký: tối đa 20 lần/phút/IP.
    if action == "login" and (locked("login", who, 8) or locked("login-ip", ip, 60)):
        return err("Thử quá nhiều lần, đợi một phút", 429)
    if action == "register" and too_many("register", 20):
        return err("Thử quá nhiều lần, đợi một phút", 429)
    if action == "register":
        try:
            with db():
                db().execute("BEGIN IMMEDIATE")   # khóa ghi để hai người không lấy cùng tên một lúc
                if find_user(name) or any(fold(r["name"]) == fold(name) for r in db().execute("SELECT name FROM users")):
                    return err("Tên này đã có người dùng", 409)
                db().execute("INSERT INTO users(name,pw,created) VALUES(?,?,?)",
                             (name, generate_password_hash(pw), now))
        except sqlite3.IntegrityError:
            return err("Tên này đã có người dùng", 409)
    code = None
    u = find_user(name)
    if not u or not check_password_hash(u["pw"], pw):
        strike("login", who); strike("login-ip", ip)
        return err("Sai tên hoặc mật khẩu", 401)
    if u["banned"]:
        return err("Tài khoản này đã bị khóa", 403)
    session.clear()
    session.update(uid=u["id"], name=u["name"], ver=u["ver"])
    if action == "register":
        with db():
            code = new_code(u["id"])
    return jsonify(user=u["name"], admin=bool(u["admin"]), code=code)


@bp.post("/api/password")
def password():
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    if too_many("pw"):
        return err("Thử quá nhiều lần, đợi một phút", 429)
    d = request.get_json(silent=True) or {}
    old, new = str(d.get("old", "")), str(d.get("new", ""))
    u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    if not check_password_hash(u["pw"], old):
        return err("Mật khẩu hiện tại không đúng", 403)
    if not 6 <= len(new) <= 100:
        return err("Mật khẩu mới cần 6–100 ký tự")
    with db():
        db().execute("UPDATE users SET pw=?, ver=ver+1 WHERE id=?", (generate_password_hash(new), u["id"]))
    session["ver"] = u["ver"] + 1
    with db():   # đổi mật khẩu thì mã cũ cũng bỏ, phòng khi người khác đã lấy mã
        return jsonify(ok=True, code=new_code(u["id"]))


@bp.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)
