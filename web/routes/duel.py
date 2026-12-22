"""Đấu online: hai người đua cùng một màn."""
import datetime
import secrets
import sqlite3
import time
from flask import (Blueprint, jsonify, request, session)
from game import (Game)
from levels import (xsb_rows)
from database import (db)
from core import (CODE_CHARS, DIRS, DUEL_WAIT, err, level, too_many)

bp = Blueprint("duel", __name__)


# ---------- đấu online: hai người đua cùng một màn, ai xong trước thắng ----------
# Máy chủ tự đi lại các bước của từng người, nên không ai khai láo được tiến độ.
# Trình duyệt hỏi máy chủ mỗi giây (không cần WebSocket, chạy được với python web/app.py).
def duel_row(code):
    return db().execute("SELECT * FROM duels WHERE code=? AND created>?",
                        (str(code).strip().upper(), time.time() - 86400)).fetchone()


@bp.post("/api/duel/create")
def duel_create():
    if "uid" not in session:
        return err("Đăng nhập để đấu online", 401)
    if too_many("duel"):
        return err("Thử lại sau một phút", 429)
    d = request.get_json(silent=True) or {}
    kind, arg = str(d.get("kind")), str(d.get("arg", ""))
    if kind not in ("classic", "gen", "daily"):
        return err("Đấu online chỉ dùng màn cổ điển, ngẫu nhiên hoặc thử thách")
    if kind == "daily":
        arg = datetime.date.today().isoformat()
    try:
        level(kind, arg)
    except (ValueError, KeyError):
        return err("Màn không tồn tại")
    now = time.time()
    with db():
        db().execute("DELETE FROM duels WHERE created<?", (now - 86400,))
        for _ in range(20):
            code = "".join(secrets.choice(CODE_CHARS) for _ in range(5))
            try:
                db().execute("INSERT INTO duels(code,kind,arg,p1,created) VALUES(?,?,?,?,?)",
                             (code, kind, arg, session["uid"], now))
                return jsonify(code=code)
            except sqlite3.IntegrityError:
                continue
    return err("Thử lại", 500)


@bp.post("/api/duel/join")
def duel_join():
    if "uid" not in session:
        return err("Đăng nhập để đấu online", 401)
    if too_many("duel"):
        return err("Thử lại sau một phút", 429)
    code = str((request.get_json(silent=True) or {}).get("code", "")).strip().upper()
    row, me = duel_row(code), session["uid"]
    if not row:
        return err("Không có phòng này")
    if me in (row["p1"], row["p2"]):
        return jsonify(code=code)
    with db():
        n = db().execute("UPDATE duels SET p2=?, start=? WHERE id=? AND p2 IS NULL",
                         (me, time.time() + DUEL_WAIT, row["id"])).rowcount
    return jsonify(code=code) if n else err("Phòng đã đủ người")


@bp.post("/api/duel/<code>")
def duel_sync(code):
    """Gửi các bước đã đi và nhận lại tiến độ của đối thủ."""
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    row, me = duel_row(code), session["uid"]
    if not row or me not in (row["p1"], row["p2"]):
        return err("Không có phòng này", 404)
    k, o = (1, 2) if me == row["p1"] else (2, 1)
    now = time.time()
    lv = level(row["kind"], row["arg"])[0]
    moves = (request.get_json(silent=True) or {}).get("moves")
    live = row["p2"] is not None and now >= row["start"]
    if live and not row["winner"] and isinstance(moves, str) and len(moves) <= 20_000:
        game = Game(lv)
        for ch in moves:
            if ch not in DIRS or not game.move(*DIRS[ch]):
                return err("Chuỗi bước đi không hợp lệ")
        with db():
            db().execute(f"UPDATE duels SET m{k}=?, on{k}=?, path{k}=? WHERE id=?",
                         (game.moves, game.boxes_on_target(), moves, row["id"]))
            if game.won:
                db().execute("UPDATE duels SET winner=? WHERE id=? AND winner IS NULL", (k, row["id"]))
        row = duel_row(code)
    names = {r["id"]: r["name"] for r in db().execute(
        "SELECT id, name FROM users WHERE id IN (?,?)", (row["p1"], row["p2"] or 0))}
    status = ("waiting" if not row["p2"] else "countdown" if now < row["start"]
              else "done" if row["winner"] else "racing")
    out = dict(code=row["code"], status=status, me=names[me], opp=names.get(row[f"p{o}"]), total=len(lv.boxes),
               wait=max(0, round(row["start"] - now, 1)) if row["p2"] else None,
               mine={"moves": row[f"m{k}"], "on": row[f"on{k}"]}, theirs={"moves": row[f"m{o}"], "on": row[f"on{o}"]},
               winner=None if not row["winner"] else ("me" if row["winner"] == k else "opp"))
    if status in ("racing", "done"):
        out.update(rows=xsb_rows(lv.grid, lv.player, lv.boxes, lv.targets), name=lv.name, par=lv.par, path=row[f"path{k}"] or "")
    return jsonify(out)
