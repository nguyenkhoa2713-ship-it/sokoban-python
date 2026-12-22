import tempfile

from app import create_app


def test_anti_boost():
    # chặn leo hạng: đã dùng trợ giúp ở màn nào thì mọi ván sau ở màn đó không xếp hạng; replay và so sánh thuật toán
    t = create_app(tempfile.mkdtemp()).test_client()
    t.post("/api/register", json={"name": "chi", "password": "123456"})
    r1 = t.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    t.post("/api/hint", json={"run": r1, "moves": ""})
    again = t.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()
    assert again["locked"]
    assert not t.post("/api/start", json={"kind": "classic", "arg": "1"}).get_json()["locked"]
    t.post("/api/finish", json={"run": again["run"], "moves": "r"})
    assert t.get("/api/board/classic:1").get_json() == []
    assert t.get("/api/replay/classic:1").status_code == 404       # chưa có ván xếp hạng
    t.post("/api/register", json={"name": "dung", "password": "123456"})
    ok = t.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    t.post("/api/finish", json={"run": ok, "moves": "r"})
    rp = t.get("/api/replay/classic:1").get_json()
    assert rp["moves"] == "r" and rp["rows"]
    cmp = t.post("/api/compare", json={"kind": "classic", "arg": "0"}).get_json()
    assert [c["algo"] for c in cmp] == ["A*", "IDA*", "Greedy", "BFS"] and cmp[0]["solved"] and cmp[0]["moves"] == 1
