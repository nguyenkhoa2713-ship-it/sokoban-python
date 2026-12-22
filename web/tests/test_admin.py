import tempfile

from app import create_app


def test_admin():
    # trang quản trị: khóa tài khoản, xóa ván, xóa map
    from make_admin import set_admin
    folder = tempfile.mkdtemp()
    app = create_app(folder)
    boss, cheat, anon = app.test_client(), app.test_client(), app.test_client()
    for cl, nm in ((boss, "sep"), (cheat, "gian")):
        assert cl.post("/api/register", json={"name": nm, "password": "123456"}).status_code == 200
    assert set_admin("sep", True, folder + "/sokoban.db") and not set_admin("khong-co", True, folder + "/sokoban.db")
    # người thường và khách không vào được
    for url in ("/api/admin/users", "/api/admin/runs", "/api/admin/maps", "/api/admin/audit"):
        assert cheat.get(url).status_code == 403 and anon.get(url).status_code == 403
    assert cheat.post("/api/admin/users/1/ban", json={"banned": True}).status_code == 403
    assert cheat.get("/admin").status_code == 302 and anon.get("/admin").status_code == 302
    assert boss.get("/admin").status_code == 200
    assert boss.get("/api/config").get_json()["admin"] and not cheat.get("/api/config").get_json()["admin"]
    # gian nộp một ván và tạo một map
    run = cheat.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    cheat.post("/api/finish", json={"run": run, "moves": "r"})
    num = cheat.post("/api/maps", json={"name": "spam", "rows": ["@$."]}).get_json()["id"]
    r2 = cheat.post("/api/start", json={"kind": "custom", "arg": str(num)}).get_json()["run"]
    cheat.post("/api/finish", json={"run": r2, "moves": "r"})
    users = {u["name"]: u for u in boss.get("/api/admin/users").get_json()}
    assert users["gian"]["wins"] == 2 and users["gian"]["maps"] == 1 and users["sep"]["admin"]
    assert [u["name"] for u in boss.get("/api/admin/users?q=GIA").get_json()] == ["gian"]
    assert boss.get("/api/board/classic:1").get_json()[0]["name"] == "gian"
    # khóa: đăng xuất ngay, không đăng nhập lại được, biến khỏi bảng xếp hạng và replay
    assert boss.post(f"/api/admin/users/{users['sep']['id']}/ban", json={"banned": True}).status_code == 403   # không khóa quản trị viên
    assert boss.post(f"/api/admin/users/{users['gian']['id']}/ban", json={"banned": True}).status_code == 200
    assert cheat.get("/api/stats").status_code == 401
    assert cheat.post("/api/login", json={"name": "gian", "password": "123456"}).status_code == 403
    assert boss.get("/api/board/classic:1").get_json() == [] and boss.get("/api/replay/classic:1").status_code == 404
    assert [u["banned"] for u in boss.get("/api/admin/users?q=gian").get_json()] == [1]
    assert boss.post(f"/api/admin/users/{users['gian']['id']}/ban", json={"banned": False}).status_code == 200
    assert cheat.post("/api/login", json={"name": "gian", "password": "123456"}).status_code == 200
    assert boss.get("/api/board/classic:1").get_json()[0]["name"] == "gian"
    assert boss.post("/api/admin/users/9999/ban", json={"banned": True}).status_code == 404
    # xóa ván lẻ, lọc, sắp xếp
    runs = boss.get("/api/admin/runs").get_json()
    assert len(runs) == 2 and {r["level_key"] for r in runs} == {"classic:1", f"custom:{num}"}
    assert [r["level_key"] for r in boss.get("/api/admin/runs?key=classic:1").get_json()] == ["classic:1"]
    assert len(boss.get("/api/admin/runs?user=gian&sort=fast").get_json()) == 2
    rid = next(r["id"] for r in runs if r["level_key"] == "classic:1")
    assert boss.post(f"/api/admin/runs/{rid}/delete", json={}).status_code == 200
    assert boss.post(f"/api/admin/runs/{rid}/delete", json={}).status_code == 404
    assert boss.get("/api/board/classic:1").get_json() == []
    # xóa map của người khác kèm ván trên map
    assert [m["author"] for m in boss.get("/api/admin/maps").get_json()] == ["gian"]
    assert boss.post(f"/api/admin/maps/{num}/delete", json={}).status_code == 200
    assert boss.get("/api/maps").get_json() == [] and boss.get("/api/admin/runs").get_json() == []
    assert cheat.post(f"/api/admin/maps/{num}/delete", json={}).status_code == 403
    # xóa mọi ván của một người
    r3 = cheat.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
    cheat.post("/api/finish", json={"run": r3, "moves": "r"})
    assert boss.post(f"/api/admin/users/{users['gian']['id']}/purge", json={}).get_json()["deleted"] == 1
    # thu quyền có hiệu lực ngay, không cần đăng nhập lại
    assert set_admin("sep", False, folder + "/sokoban.db")
    assert boss.get("/api/admin/users").status_code == 403
    set_admin("sep", True, folder + "/sokoban.db")
    log = [a["action"] for a in boss.get("/api/admin/audit").get_json()]
    assert log[0] == "xóa mọi ván" and "khóa tài khoản" in log and "xóa map" in log and "xóa ván" in log
