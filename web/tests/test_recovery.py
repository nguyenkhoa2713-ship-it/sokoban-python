import tempfile

from app import create_app


def test_recovery():
    # mã khôi phục, kèm nâng cấp database chưa có cột recovery
    import sqlite3
    from reset_password import reset
    folder = tempfile.mkdtemp()
    create_app(folder)
    with sqlite3.connect(folder + "/sokoban.db") as db:
        db.execute("ALTER TABLE users DROP COLUMN recovery")
    app = create_app(folder)
    u, v = app.test_client(), app.test_client()
    code = u.post("/api/register", json={"name": "em", "password": "123456"}).get_json()["code"]
    body = {"name": "em", "code": code.lower().replace("-", " "), "new": "abcdef"}
    assert v.post("/api/recover", json={**body, "code": "sai"}).status_code == 403
    code2 = v.post("/api/recover", json=body).get_json()["code"]
    assert code2 != code and v.post("/api/recover", json=body).status_code == 403   # mã dùng một lần
    assert u.get("/api/stats").status_code == 401                                   # phiên cũ bị đăng xuất
    assert u.post("/api/login", json={"name": "em", "password": "abcdef"}).get_json()["code"] is None
    assert u.post("/api/recovery", json={"password": "sai123"}).status_code == 403
    code3 = u.post("/api/recovery", json={"password": "abcdef"}).get_json()["code"]
    assert v.post("/api/recover", json={**body, "code": code2}).status_code == 403
    reset("em", folder + "/sokoban.db")
    assert v.post("/api/recover", json={**body, "code": code3}).status_code == 403
