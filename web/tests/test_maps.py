import tempfile

from app import create_app


def test_maps():
    m = create_app(tempfile.mkdtemp()).test_client()
    m.post("/api/register", json={"name": "ve", "password": "123456"})
    assert m.post("/api/maps", json={"name": "x", "rows": ["###"]}).status_code == 400
    num = m.post("/api/maps", json={"name": "x", "rows": ["@$."]}).get_json()["id"]
    run = m.post("/api/start", json={"kind": "custom", "arg": str(num)}).get_json()["run"]
    assert m.post("/api/finish", json={"run": run, "moves": "r"}).get_json()["stars"] == 3
    assert m.post("/api/start", json={"kind": "custom", "arg": str(num), "duo": True}).get_json()["run"] is None
    other = m.application.test_client()
    other.post("/api/register", json={"name": "la", "password": "123456"})
    assert other.post("/api/maps", json={"id": num, "name": "y", "rows": ["@$."]}).status_code == 403
    assert other.post(f"/api/maps/{num}/delete", json={}).status_code == 403
    assert m.get(f"/api/maps/{num}").get_json()["rows"] == ["@$."]
    assert m.post("/api/maps", json={"id": num, "name": "y", "rows": ["@-$."]}).status_code == 200
    assert m.get(f"/api/board/custom:{num}").get_json() == []
    assert m.post(f"/api/maps/{num}/delete", json={}).status_code == 200
    assert m.get("/api/maps").get_json() == []
