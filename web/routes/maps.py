"""Map tự tạo: xem, lưu, xóa, báo cáo."""
import time
from flask import (Blueprint, jsonify, request, session)
from game import (Game)
from levels import (parse_xsb)
from search import (best_solution)
from database import (db)
from core import (HIDE_AT, err, playable, too_many)

bp = Blueprint("maps", __name__)


def own_map(num):
    return db().execute("SELECT * FROM maps WHERE id=? AND user_id=?",
                        (str(num), session.get("uid"))).fetchone()


def drop_map(num):
    # xóa cả ván chơi, vì SQLite có thể cấp lại id này cho map mới
    db().execute("DELETE FROM runs WHERE level_key=?", (f"custom:{num}",))
    db().execute("DELETE FROM seen WHERE level_key=?", (f"custom:{num}",))
    db().execute("DELETE FROM reports WHERE map_id=?", (num,))
    db().execute("DELETE FROM maps WHERE id=?", (num,))


@bp.get("/api/maps/<int(max=9223372036854775807):num>")
def read_map(num):
    m = own_map(num)
    return jsonify(name=m["name"], rows=m["xsb"].split("\n")) if m else err("Không phải map của bạn", 403)


@bp.post("/api/maps/<int(max=9223372036854775807):num>/delete")
def delete_map(num):
    if not own_map(num):
        return err("Bạn chỉ xóa được map của mình", 403)
    with db():
        drop_map(num)
    return jsonify(ok=True)


@bp.get("/api/maps")
def maps():
    uid = session.get("uid", 0)
    rows = db().execute(
        "SELECT maps.id, maps.name, users.name author, hidden FROM maps JOIN users ON users.id=user_id "
        "WHERE user_id=? OR (hidden=0 AND banned=0 AND NOT EXISTS("
        "SELECT 1 FROM reports WHERE map_id=maps.id AND reports.user_id=?)) "
        "ORDER BY maps.id DESC LIMIT 100", (uid, uid))
    return jsonify([dict(r) for r in rows])


@bp.post("/api/maps/<int(max=9223372036854775807):num>/report")
def report_map(num):
    uid = session.get("uid")
    if not uid:
        return err("Đăng nhập để báo cáo", 401)
    if too_many("report"):
        return err("Báo cáo quá nhiều lần, đợi một phút", 429)
    # tài khoản mới lập chỉ để báo cáo thì chưa được tính
    if not db().execute("SELECT 1 FROM runs WHERE user_id=? AND won=1", (uid,)).fetchone():
        return err("Thắng ít nhất một màn rồi mới báo cáo được", 403)
    m = playable(num)
    if not m:
        return err("Không có map này", 404)
    if m["user_id"] == uid:
        return err("Không thể báo cáo map của mình")
    with db():
        db().execute("INSERT OR IGNORE INTO reports VALUES(?,?,?)", (num, uid, time.time()))
        db().execute(
            "UPDATE maps SET hidden=1 WHERE id=? AND approved=0 AND (SELECT COUNT(*) FROM reports "
            "JOIN users ON users.id=user_id WHERE map_id=? AND banned=0)>=?", (num, num, HIDE_AT))
    return jsonify(ok=True)


@bp.post("/api/maps")
def save_map():
    if "uid" not in session:
        return err("Đăng nhập để lưu map", 401)
    if too_many("map"):
        return err("Lưu quá nhiều lần, đợi một phút", 429)
    d = request.get_json(silent=True) or {}
    name, rows = str(d.get("name", "")).strip(), d.get("rows")
    if not 1 <= len(name) <= 30:
        return err("Tên map 1–30 ký tự")
    if not (isinstance(rows, list) and 0 < len(rows) <= 12 and all(
            isinstance(r, str) and 0 < len(r) <= 12 and set(r) <= set("#-.$*@+") for r in rows)):
        return err("Map không hợp lệ")
    old = None
    if d.get("id") is not None:          # sửa map đã có
        old = own_map(d["id"])
        if not old:
            return err("Bạn chỉ sửa được map của mình", 403)
    elif db().execute("SELECT COUNT(*) FROM maps WHERE user_id=?", (session["uid"],)).fetchone()[0] >= 20:
        return err("Mỗi người tối đa 20 map")
    xsb = "\n".join(rows)
    try:
        lv = parse_xsb(xsb)
    except ValueError as e:
        return err(str(e))
    if Game(lv).is_win():
        return err("Map đã thắng sẵn, hãy để ít nhất một thùng ngoài đích")
    if not best_solution(lv.grid, lv.targets, lv.player, set(lv.boxes), 4.0):
        return err("Không tìm được lời giải, hãy sửa map")
    with db():
        if old:
            num = old["id"]
            db().execute("UPDATE maps SET name=?, xsb=? WHERE id=?", (name, xsb, num))
            if old["approved"] and (name, xsb) != (old["name"], old["xsb"]):
                # nội dung đã duyệt bị đổi: cho báo cáo lại từ đầu
                db().execute("UPDATE maps SET approved=0 WHERE id=?", (num,))
                db().execute("DELETE FROM reports WHERE map_id=?", (num,))
            if xsb != old["xsb"]:        # đổi bản đồ thì thành tích cũ không còn đúng
                db().execute("DELETE FROM runs WHERE level_key=?", (f"custom:{num}",))
                db().execute("DELETE FROM seen WHERE level_key=?", (f"custom:{num}",))
        else:
            num = db().execute("INSERT INTO maps(user_id,name,xsb) VALUES(?,?,?)",
                               (session["uid"], name, xsb)).lastrowid
    return jsonify(id=num)
