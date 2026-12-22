import tempfile

from app import create_app


def test_reset_password():
    # admin đặt lại mật khẩu
    from reset_password import reset
    folder = tempfile.mkdtemp()
    a = create_app(folder).test_client()
    a.post("/api/register", json={"name": "cu", "password": "123456"})
    temp = reset("cu", folder + "/sokoban.db")
    assert temp and reset("khong-co", folder + "/sokoban.db") is None
    assert a.get("/api/stats").status_code == 401
    assert a.post("/api/login", json={"name": "cu", "password": temp}).status_code == 200
