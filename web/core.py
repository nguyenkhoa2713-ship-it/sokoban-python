"""Hằng số và hàm dùng chung cho các nhóm API."""
import datetime
import time
from functools import (lru_cache)
from flask import (current_app, jsonify, request, session)
from levelgen import (DIFFICULTY, generate_level)
from levels import (CLASSIC, classic_level, parse_xsb)
from search import (best_solution)
from database import (db)

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # bỏ I, O, 0, 1 cho khỏi chép nhầm
MAX_SPEED = 8    # bước/giây; ván nhanh hơn mức này không xếp hạng
SHORT_RUN = 16   # ván ngắn đến mức này thì không xét, vì bấm dồn vài phím là chuyện thường
IDLE_CAP = 20   # giây: khoảng trống giữa hai lần báo "đang chơi" chỉ tính tối đa bằng này
DUEL_WAIT = 3   # giây đếm ngược khi người thứ hai vào phòng đấu
HIDE_AT = 3   # số người báo cáo để map tự ẩn
DIRS = {"u": (0, -1), "d": (0, 1), "l": (-1, 0), "r": (1, 0)}


@lru_cache(maxsize=256)
def level(kind, arg):
    """Trả về (level, key). Cùng tham số luôn ra cùng map."""
    if kind == "classic":
        i = int(arg)
        if not 0 <= i < len(CLASSIC):
            raise ValueError
        lv = classic_level(i)
        sol = best_solution(lv.grid, lv.targets, lv.player, set(lv.boxes), 4.0)
        lv.par = len(sol or [])
        return lv, f"classic:{i + 1}"
    if kind == "gen":
        diff, n = arg.rsplit(":", 1)
        n = int(n)
        if not 1 <= n <= 999:
            raise ValueError
        boxes, extra = DIFFICULTY[diff]
        lv = generate_level(n, boxes, extra)
        lv.par, lv.name = len(lv.solution), f"Màn {n}, {diff}"
        return lv, f"gen:{boxes}:{extra}:{n}"
    if kind == "custom":                     # arg = "<id>\n<map XSB>"
        num, xsb = arg.split("\n", 1)
        lv = parse_xsb(xsb, name=f"Map tự tạo #{num}")
        lv.solution = best_solution(lv.grid, lv.targets, lv.player, set(lv.boxes), 4.0) or []
        lv.par = len(lv.solution)
        return lv, f"custom:{num}"
    if kind == "daily":
        day = datetime.date.fromisoformat(arg)
        lv = generate_level(8, 14, 1, seed_key=day.toordinal())
        lv.par, lv.name = len(lv.solution), f"Thử thách ngày {day:%d/%m}"
        return lv, f"daily:{arg}"
    raise ValueError


def err(msg, code=400):
    return jsonify(error=msg), code


def too_many(bucket="", limit=10):
    now = time.time()
    who = (bucket, request.remote_addr)
    recent = [t for t in current_app.extensions["tries"].get(who, []) if now - t < 60]
    if len(recent) >= limit:
        return True
    current_app.extensions["tries"][who] = recent + [now]
    return False


def locked(bucket, key, limit):
    """Đã sai quá `limit` lần trong 1 phút chưa (chỉ xem, không đếm thêm)."""
    now = time.time()
    recent = [t for t in current_app.extensions["tries"].get((bucket, key), []) if now - t < 60]
    current_app.extensions["tries"][(bucket, key)] = recent
    return len(recent) >= limit


def strike(bucket, key):
    current_app.extensions["tries"].setdefault((bucket, key), []).append(time.time())


def admin_user():
    """Quản trị viên đang đăng nhập (đọc lại từ database mỗi lần, nên thu quyền là có hiệu lực ngay)."""
    if "uid" not in session:
        return None
    u = db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    return u if u and u["admin"] and not u["banned"] else None


def playable(num):
    """Map đã ẩn hoặc của người bị khóa: chỉ tác giả và quản trị viên còn mở được."""
    m = db().execute("SELECT maps.*, users.banned FROM maps JOIN users ON users.id=user_id "
                     "WHERE maps.id=?", (num,)).fetchone()
    if m and (m["hidden"] or m["banned"]) and m["user_id"] != session.get("uid") and not admin_user():
        return None
    return m


def hidden_from_me(key):
    kind, _, num = key.partition(":")
    return kind == "custom" and not playable(num)
