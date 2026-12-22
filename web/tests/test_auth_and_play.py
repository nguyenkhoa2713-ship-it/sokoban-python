import tempfile

from app import create_app


def test_auth_and_play():
    c = create_app(tempfile.mkdtemp()).test_client()
    assert c.post("/api/register", json={"name": "an", "password": "123456"}).status_code == 200
    run = c.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    assert c.get("/api/stats").get_json()["played"] == 0    # mở màn chưa tính
    c.post("/api/moved", json={"run": run})
    assert c.get("/api/stats").get_json()["played"] == 1
    assert c.post("/api/finish", json={"run": run, "moves": "l"}).status_code == 400   # gian lận
    assert c.post("/api/finish", json={"run": run, "moves": "r"}).get_json()["stars"] == 3
    assert c.post("/api/finish", json={"run": run, "moves": "r"}).status_code == 400   # nộp 2 lần
    assert c.get("/api/board/classic:1").get_json()[0]["name"] == "an"
    assert c.get("/api/stats").get_json()["wins"] == 1
    for diff in c.get("/api/config").get_json()["diffs"]:
        assert c.post("/api/start", json={"kind": "gen", "arg": f"{diff}:1"}).status_code == 200
    assert c.post("/api/start", json={"kind": "daily"}).status_code == 200
    # cùng số bước: bảng phải lấy ván nhanh nhất
    import time
    for wait in (0.6, 0):
        run = c.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
        time.sleep(wait)
        fast = c.post("/api/finish", json={"run": run, "moves": "r"}).get_json()["seconds"]
    top = c.get("/api/board/classic:1").get_json()
    assert len(top) == 1 and top[0]["seconds"] <= fast
    assert c.get("/api/progress").get_json() == {"classic:1": 3}
    h = c.get("/api/history").get_json()
    assert len(h) == 3 and h[0]["level_key"] == "classic:1" and h[0]["stars"] == 3
    other = c.application.test_client()
    cred = {"name": "an", "password": "123456"}
    assert other.post("/api/login", json=cred).status_code == 200
    assert c.post("/api/password", json={"old": "sai123", "new": "abcdef"}).status_code == 403
    assert c.post("/api/password", json={"old": "123456", "new": "abcdef"}).status_code == 200
    assert c.get("/api/stats").status_code == 200           # máy đang đổi vẫn đăng nhập
    assert other.get("/api/stats").status_code == 401       # máy khác bị đăng xuất
    assert other.post("/api/login", json=cred).status_code == 401
    c.post("/api/logout", json={})
    assert c.get("/api/history").status_code == 401
    c.post("/api/register", json={"name": "binh", "password": "123456"})
    run = c.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    assert c.post("/api/hint", json={"run": run, "moves": ""}).get_json()["moves"] == "r"
    assert c.post("/api/finish", json={"run": run, "moves": "r"}).get_json()["assisted"]
    assert "binh" not in [e["name"] for e in c.get("/api/board/classic:1").get_json()]
    run = c.post("/api/start", json={"kind": "gen", "arg": c.get("/api/config").get_json()["diffs"][0] + ":1"}).get_json()["run"]
    assert c.post("/api/hint", json={"run": run, "moves": ""}).status_code == 200
