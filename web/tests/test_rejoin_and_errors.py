import tempfile
import time

from app import create_app


def test_rejoin_and_errors():
    app_dir = tempfile.mkdtemp()
    app = create_app(app_dir)
    boss, author, other = app.test_client(), app.test_client(), app.test_client()
    for cl, nm in ((boss, "sep"), (author, "tacgia"), (other, "khac")):
        cl.post("/api/register", json={"name": nm, "password": "123456"})
    from make_admin import set_admin
    set_admin("sep", db_path=app_dir + "/sokoban.db")
    # đấu online: máy chủ trả lại các bước đã đi để vào lại phòng
    code = author.post("/api/duel/create", json={"kind": "classic", "arg": "1"}).get_json()["code"]
    other.post("/api/duel/join", json={"code": code})
    time.sleep(3.1)
    step = next(m for m in "udlr" if other.post(f"/api/duel/{code}", json={"moves": m}).status_code == 200)
    assert other.post(f"/api/duel/{code}", json={"moves": None}).get_json()["path"] == step

    for url in ("/api/login", "/api/start", "/api/finish", "/api/duel/join"):
        assert other.post(url, json=[1]).status_code == 400
    assert boss.post("/api/admin/users/99999999999999999999/ban", json={}).status_code == 404
    for nm, want in (("Đức", 200), ("đức", 409), ("ĐỨC", 409)):
        assert other.post("/api/register", json={"name": nm, "password": "123456"}).status_code == want
    assert other.post("/api/login", json={"name": "đức", "password": "123456"}).get_json()["user"] == "Đức"
