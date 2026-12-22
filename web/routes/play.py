"""Ván chơi: bắt đầu, đang chơi, gợi ý, nộp kết quả, replay, so sánh."""
import datetime
import time
from flask import (Blueprint, jsonify, request, session)
from game import (Game)
from levels import (xsb_rows)
from search import (best_solution, run as search_run)
from storage import (stars_for)
from database import (db)
from core import (DIRS, IDLE_CAP, MAX_SPEED, SHORT_RUN, err, hidden_from_me, level, playable,
    too_many)

bp = Blueprint("play", __name__)


@bp.post("/api/start")
def start():
    d = request.get_json(silent=True) or {}
    kind, arg = str(d.get("kind")), str(d.get("arg", ""))
    if kind == "daily":
        arg = datetime.date.today().isoformat()
    if kind == "custom":
        m = playable(arg)
        if not m:
            return err("Màn không tồn tại")
        arg = f"{m['id']}\n{m['xsb']}"
    try:
        lv, key = level(kind, arg)
    except (ValueError, KeyError):
        return err("Màn không tồn tại")
    if kind == "custom":
        lv.name = m["name"]
    run = None
    if "uid" in session and not d.get("duo"):
        used = db().execute("SELECT 1 FROM runs WHERE user_id=? AND level_key=? AND assisted=1 "
                            "UNION SELECT 1 FROM seen WHERE user_id=? AND level_key=?",
                            (session["uid"], key) * 2).fetchone()
        now = time.time()
        with db():
            run = db().execute("INSERT INTO runs(user_id,level_key,kind,arg,started,assisted,active,beat) VALUES(?,?,?,?,?,?,0,?)",
                               (session["uid"], key, kind, arg, now, 1 if used else 0, now)).lastrowid
    return jsonify(run=run, key=key, name=lv.name, par=lv.par, locked=bool(run and used),
                   rows=xsb_rows(lv.grid, lv.player, lv.boxes, lv.targets))


@bp.post("/api/moved")
def moved():
    d = request.get_json(silent=True) or {}
    with db():
        db().execute("UPDATE runs SET moved=1 WHERE id=? AND user_id=?",
                     (str(d.get("run")), session.get("uid")))
    return jsonify(ok=True)


@bp.post("/api/beat")
def beat():
    """Trình duyệt báo 'đang chơi' mỗi ~10 giây khi tab đang mở; lúc bỏ đi không báo nên không bị tính giờ."""
    d = request.get_json(silent=True) or {}
    now = time.time()
    run = db().execute("SELECT started, beat FROM runs WHERE id=? AND user_id=? AND won=0",
                       (str(d.get("run")), session.get("uid"))).fetchone()
    if run:
        gap = min(max(now - (run["beat"] or run["started"]), 0), IDLE_CAP)
        with db():
            db().execute("UPDATE runs SET active=COALESCE(active,0)+?, beat=? WHERE id=?", (gap, now, str(d.get("run"))))
    return jsonify(ok=True)


@bp.post("/api/hint")
def hint():
    if "uid" not in session:
        return err("Đăng nhập để dùng gợi ý", 401)
    d = request.get_json(silent=True) or {}
    path = d.get("moves", "")
    run = db().execute("SELECT * FROM runs WHERE id=? AND user_id=? AND won=0",
                       (str(d.get("run")), session["uid"])).fetchone()
    if not run or not isinstance(path, str) or len(path) > 20_000:
        return err("Ván không hợp lệ, hãy bấm Chơi lại")
    game = Game(level(run["kind"], run["arg"])[0])
    for ch in path:
        if ch not in DIRS or not game.move(*DIRS[ch]):
            return err("Chuỗi bước đi không hợp lệ")
    lv = game.level
    # còn đi đúng lời giải sẵn thì dùng tiếp, lệch rồi thì giải lại từ vị trí hiện tại
    if not game.deviated and lv.solution:
        sol = lv.solution[game.plan_index:]
    else:
        sol = best_solution(lv.grid, lv.targets, game.player, set(game.boxes), 4.0)
    if not sol:
        return err("AI chưa giải được từ thế này, thử Hoàn tác vài bước", 422)
    with db():   # đánh dấu mọi ván dở của người này ở màn này
        db().execute("UPDATE runs SET assisted=1 WHERE user_id=? AND level_key=? AND won=0",
                     (session["uid"], run["level_key"]))
    names = {v: k for k, v in DIRS.items()}
    return jsonify(moves="".join(names[tuple(m)] for m in sol))


@bp.post("/api/finish")
def finish():
    if "uid" not in session:
        return err("Cần đăng nhập để lưu", 401)
    d = request.get_json(silent=True) or {}
    path = d.get("moves")
    run = db().execute("SELECT * FROM runs WHERE id=? AND user_id=? AND won=0",
                       (str(d.get("run")), session["uid"])).fetchone()
    if not run or not isinstance(path, str) or not 0 < len(path) <= 20_000:
        return err("Ván không hợp lệ")
    # chống gian lận: server tự đi lại từng bước, tự tính giờ, không tin số từ trình duyệt
    game = Game(level(run["kind"], run["arg"])[0])
    pushes = 0
    for ch in path:
        if ch not in DIRS or not game.move(*DIRS[ch]):
            return err("Chuỗi bước đi không hợp lệ")
        pushes += game.last_move[1] is not None
    if not game.won:
        return err("Chưa thắng màn này")
    now = time.time()
    elapsed = now - run["started"]      # giờ thật: dùng để chống chạy nhanh bất thường
    if run["beat"] is None:             # ván cũ chưa có báo "đang chơi": giữ cách tính cũ
        secs = round(elapsed, 1)
    else:                               # chỉ tính lúc đang chơi, không tính lúc bỏ đi
        active = (run["active"] or 0) + min(max(now - run["beat"], 0), IDLE_CAP)
        secs = round(min(active, elapsed), 1)
    fast = game.moves > SHORT_RUN and elapsed < game.moves / MAX_SPEED
    stars = 0 if run["assisted"] else stars_for(game.moves, game.level.par)
    with db():
        db().execute("UPDATE runs SET won=1,moves=?,pushes=?,seconds=?,stars=?,path=?,fast=? WHERE id=? AND won=0",
                     (game.moves, pushes, secs, stars, path, int(fast), run["id"]))
    return jsonify(moves=game.moves, seconds=secs, stars=stars, assisted=bool(run["assisted"]), fast=fast)


@bp.get("/api/replay/<key>")
def replay(key):
    if "uid" not in session:
        return err("Đăng nhập để xem replay", 401)
    if hidden_from_me(key):
        return err("Không có map này", 404)
    if key.startswith("daily:") and key[6:] >= datetime.date.today().isoformat():
        return err("Replay thử thách hôm nay mở từ ngày mai", 403)
    # ván xếp hạng 1 của màn: ít bước nhất, bằng bước thì nhanh nhất
    r = db().execute("SELECT user_id, kind, arg, path FROM runs JOIN users ON users.id=user_id WHERE level_key=? AND won=1 "
                     "AND assisted=0 AND fast=0 AND banned=0 AND path IS NOT NULL ORDER BY moves, seconds LIMIT 1", (key,)).fetchone()
    if not r:
        return err("Chưa có ván nào để xem lại", 404)
    lv = level(r["kind"], r["arg"])[0]
    if r["user_id"] != session["uid"]:   # đã thấy lời giải người khác: từ giờ ván ở màn này không xếp hạng
        with db():
            db().execute("INSERT OR IGNORE INTO seen VALUES(?,?)", (session["uid"], key))
            db().execute("UPDATE runs SET assisted=1 WHERE user_id=? AND level_key=? AND won=0", (session["uid"], key))
    return jsonify(name=lv.name, moves=r["path"], rows=xsb_rows(lv.grid, lv.player, lv.boxes, lv.targets))


@bp.post("/api/compare")
def compare():
    # chạy vài thuật toán trên cùng một màn để so sánh (tốn CPU nên giới hạn tần suất)
    if "uid" not in session:
        return err("Đăng nhập để so sánh thuật toán", 401)
    if too_many("cmp", 2):
        return err("So sánh quá nhiều lần, đợi một phút", 429)
    d = request.get_json(silent=True) or {}
    kind, arg = str(d.get("kind")), str(d.get("arg", ""))
    if kind == "daily":
        arg = datetime.date.today().isoformat()
    if kind == "custom":
        m = playable(arg)
        if not m:
            return err("Màn không tồn tại")
        arg = f"{m['id']}\n{m['xsb']}"
    try:
        lv = level(kind, arg)[0]
    except (ValueError, KeyError):
        return err("Màn không tồn tại")
    out = []
    for algo in ("A*", "IDA*", "Greedy", "BFS"):
        r = search_run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), max_nodes=200_000, time_limit=2.0)
        out.append(dict(algo=algo, solved=r.solved, moves=len(r.path) if r.solved else None,
                        expanded=r.expanded, seconds=round(r.seconds, 2), status=r.status))
    return jsonify(out)
