import tempfile
import sqlite3

from app import create_app


def test_daily_streak():
    # chuỗi ngày thử thách
    import datetime
    folder = tempfile.mkdtemp()
    s = create_app(folder).test_client()
    s.post("/api/register", json={"name": "deu", "password": "123456"})
    def days(*ago):
        with sqlite3.connect(folder + "/sokoban.db") as db:
            db.execute("DELETE FROM runs")
            for n in ago:
                d = (datetime.date.today() - datetime.timedelta(n)).isoformat()
                db.execute("INSERT INTO runs(user_id,level_key,kind,arg,started,won,moves,pushes,seconds) "
                           "VALUES(1,?,'daily',?,0,1,1,1,1)", ("daily:" + d, d))
        t = s.get("/api/stats").get_json()
        return t["streak"], t["best_streak"]
    assert days() == (0, 0)
    assert days(0, 1, 2) == (3, 3)
    assert days(1, 2) == (2, 2)                 # hôm nay chưa chơi
    assert days(2, 3, 4) == (0, 3)              # đã đứt
    assert days(0, 5, 6, 7) == (1, 3)
    # huy hiệu
    with sqlite3.connect(folder + "/sokoban.db") as db:
        db.execute("DELETE FROM runs")
    b = {x["id"]: x for x in s.get("/api/stats").get_json()["badges"]}
    assert not b["first"]["got"] and not b["streak"]["got"]
    with sqlite3.connect(folder + "/sokoban.db") as db:
        db.execute("INSERT INTO runs(user_id,level_key,kind,arg,started,won,moves,pushes,seconds,stars) "
                   "VALUES(1,'classic:1','classic','0',0,1,1,1,1,3)")
    b = {x["id"]: x for x in s.get("/api/stats").get_json()["badges"]}
    assert b["first"]["got"] and not b["classic"]["got"] and not b["stars"]["got"]
    with sqlite3.connect(folder + "/sokoban.db") as db:
        for i in range(2, 12):
            db.execute("INSERT INTO runs(user_id,level_key,kind,arg,started,won,moves,pushes,seconds,stars) "
                       "VALUES(1,?,'classic',?,0,1,1,1,1,3)", (f"classic:{i}", str(i - 1)))
    b = {x["id"]: x for x in s.get("/api/stats").get_json()["badges"]}
    assert b["stars"]["got"]                    # 11 màn ba sao
    days(0, 1, 2, 3, 4, 5, 6)                   # xóa ván, dựng chuỗi 7 ngày
    b = {x["id"]: x for x in s.get("/api/stats").get_json()["badges"]}
    assert b["streak"]["got"] and b["first"]["got"] and not b["stars"]["got"]
