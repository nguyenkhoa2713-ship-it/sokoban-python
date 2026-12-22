import tempfile

from app import create_app


def test_replay_fix():
    # ---------- 5 lỗi đã sửa ----------
    app = create_app(tempfile.mkdtemp())
    top, copy, anon = app.test_client(), app.test_client(), app.test_client()
    top.post("/api/register", json={"name": "Đức", "password": "123456"})
    copy.post("/api/register", json={"name": "chep", "password": "123456"})
    def play(cl, kind="classic", arg="0"):
        return cl.post("/api/start", json={"kind": kind, "arg": arg}).get_json()
    top.post("/api/finish", json={"run": play(top)["run"], "moves": "r"})
    assert anon.get("/api/replay/classic:1").status_code == 401
    assert not top.get("/api/replay/classic:1").get_json().get("error") and not play(top)["locked"]   # xem ván của mình
    old = play(copy)["run"]
    assert copy.get("/api/replay/classic:1").status_code == 200
    assert copy.post("/api/finish", json={"run": old, "moves": "r"}).get_json()["assisted"]
    assert play(copy)["locked"]
    assert top.get(f"/api/replay/daily:{play(top, 'daily')['key'][6:]}").status_code == 403
    num = top.post("/api/maps", json={"name": "an", "rows": ["@$."]}).get_json()["id"]
    top.post("/api/finish", json={"run": play(top, "custom", str(num))["run"], "moves": "r"})
