import tempfile
import time

from app import create_app


def test_duel():
    folder = tempfile.mkdtemp()
    # đấu online
    a = create_app(folder).test_client(); bb = create_app(folder).test_client()
    assert a.post("/api/duel/create", json={"kind": "classic", "arg": "0"}).status_code == 401
    a.post("/api/register", json={"name": "ha", "password": "123456"})
    bb.post("/api/register", json={"name": "binh", "password": "123456"})
    assert a.post("/api/duel/create", json={"kind": "custom", "arg": "1"}).status_code == 400
    code = a.post("/api/duel/create", json={"kind": "classic", "arg": "0"}).get_json()["code"]
    st = a.post(f"/api/duel/{code}", json={}).get_json()
    assert st["status"] == "waiting" and st["opp"] is None and "rows" not in st
    assert bb.post("/api/duel/join", json={"code": "ZZZZZ"}).status_code == 400
    assert bb.post("/api/duel/join", json={"code": code.lower()}).status_code == 200
    third = create_app(folder).test_client(); third.post("/api/register", json={"name": "chi", "password": "123456"})
    assert third.post("/api/duel/join", json={"code": code}).status_code == 400       # phòng đủ người
    assert third.post(f"/api/duel/{code}", json={}).status_code == 404
    st = a.post(f"/api/duel/{code}", json={"moves": "r"}).get_json()
    assert st["status"] == "countdown" and st["opp"] == "binh" and "rows" not in st and st["mine"]["moves"] == 0
    time.sleep(3.1)
    assert bb.post(f"/api/duel/{code}", json={"moves": "lll"}).status_code == 400     # bước sai
    st = a.post(f"/api/duel/{code}", json={"moves": ""}).get_json()
    assert st["status"] == "racing" and st["rows"] and st["total"] >= 1
    st = bb.post(f"/api/duel/{code}", json={"moves": "r"}).get_json()
    assert st["status"] == "done" and st["winner"] == "me"
    st = a.post(f"/api/duel/{code}", json={"moves": "r"}).get_json()
    assert st["winner"] == "opp" and st["theirs"]["moves"] == 1 and st["mine"]["moves"] == 0   # thua thì không ghi đè
