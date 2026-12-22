"""Bảng xếp hạng, tiến độ, lịch sử, chuỗi ngày, huy hiệu."""
import datetime
from flask import (Blueprint, jsonify, session)
from levels import (CLASSIC)
from database import (db)
from core import (err, hidden_from_me)

bp = Blueprint("stats", __name__)


@bp.get("/api/board/<key>")
def board(key):
    if hidden_from_me(key):
        return err("Không có map này", 404)
    # mỗi người một ván tốt nhất: ít bước nhất, bằng bước thì nhanh nhất
    rows = db().execute(
        "SELECT name, moves, seconds FROM (SELECT user_id, moves, seconds, ROW_NUMBER() OVER "
        "(PARTITION BY user_id ORDER BY moves, seconds) pos FROM runs WHERE level_key=? AND won=1 AND assisted=0 AND fast=0) "
        "JOIN users ON users.id=user_id WHERE pos=1 AND banned=0 ORDER BY moves, seconds LIMIT 10", (key,))
    return jsonify([dict(r) for r in rows])


@bp.get("/api/progress")
def progress():
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    rows = db().execute("SELECT level_key, MAX(stars) s FROM runs WHERE user_id=? AND won=1 "
                        "GROUP BY level_key", (session["uid"],))
    return jsonify({r["level_key"]: r["s"] for r in rows})


@bp.get("/api/history")
def history():
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    rows = db().execute(
        "SELECT level_key, started, moves, seconds, stars, assisted, fast FROM runs "
        "WHERE user_id=? AND won=1 ORDER BY id DESC LIMIT 20", (session["uid"],))
    return jsonify([dict(r) for r in rows])


def daily_streak(uid):
    """(chuỗi hiện tại, chuỗi dài nhất): số ngày liên tiếp tự giải màn thử thách."""
    rows = db().execute("SELECT DISTINCT arg FROM runs WHERE user_id=? AND kind='daily' AND won=1 "
                        "AND assisted=0 ORDER BY arg", (uid,))
    run = best = 0
    last = None
    for r in rows:
        day = datetime.date.fromisoformat(r["arg"])
        run = run + 1 if last and (day - last).days == 1 else 1
        best, last = max(best, run), day
    # hôm nay chưa chơi thì chuỗi tính đến hôm qua vẫn còn
    alive = last and (datetime.date.today() - last).days <= 1
    return run if alive else 0, best


def badges(uid, best_streak):
    """Huy hiệu tính thẳng từ lịch sử ván, nên người chơi cũ cũng được nhận."""
    won = {r["level_key"]: r["s"] for r in db().execute(
        "SELECT level_key, MAX(stars) s FROM runs WHERE user_id=? AND won=1 GROUP BY level_key", (uid,))}
    classic = sum(k.startswith("classic:") for k in won)
    three = sum(v == 3 for v in won.values())
    return [
        {"id": "first", "name": "Chiến thắng đầu tiên", "desc": "Thắng một ván bất kỳ", "got": bool(won)},
        {"id": "classic", "name": "Bậc thầy cổ điển",
         "desc": f"Qua hết {len(CLASSIC)} màn cổ điển ({classic}/{len(CLASSIC)})", "got": classic >= len(CLASSIC)},
        {"id": "stars", "name": "Ba sao x10", "desc": f"Ba sao ở 10 màn khác nhau ({min(three, 10)}/10)",
         "got": three >= 10},
        {"id": "streak", "name": "Bền bỉ", "desc": f"Chuỗi thử thách 7 ngày ({min(best_streak, 7)}/7)",
         "got": best_streak >= 7},
    ]


@bp.get("/api/stats")
def stats():
    if "uid" not in session:
        return err("Cần đăng nhập", 401)
    r = db().execute(
        "SELECT COALESCE(SUM(moved OR won),0) played, COALESCE(SUM(won),0) wins, COUNT(DISTINCT CASE WHEN won THEN level_key END) levels,"
        " COALESCE(SUM(moves),0) moves, COALESCE(SUM(pushes),0) pushes, COALESCE(SUM(seconds),0) seconds"
        " FROM runs WHERE user_id=?", (session["uid"],)).fetchone()
    streak, best = daily_streak(session["uid"])
    return jsonify({**dict(r), "streak": streak, "best_streak": best,
                    "badges": badges(session["uid"], best)})
