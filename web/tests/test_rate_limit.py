import tempfile
import time

from app import create_app


def test_rate_limit():
    # giới hạn tốc độ
    app = create_app(tempfile.mkdtemp())
    p = app.test_client()
    p.post("/api/register", json={"name": "nhanh", "password": "123456"})
    num = p.post("/api/maps", json={"name": "dai", "rows": ["######", "#-@$.#", "######"]}).get_json()["id"]
    path = "lr" * 10 + "r"   # 21 bước, cần ít nhất 2,6 giây
    def play(wait):
        r = p.post("/api/start", json={"kind": "custom", "arg": num}).get_json()["run"]
        time.sleep(wait)
        return p.post("/api/finish", json={"run": r, "moves": path}).get_json()
    assert play(0)["fast"] and p.get(f"/api/board/custom:{num}").get_json() == []
    assert p.get(f"/api/replay/custom:{num}").status_code == 404
    assert not play(2.8)["fast"] and len(p.get(f"/api/board/custom:{num}").get_json()) == 1
