import tempfile

from app import create_app


def test_reports():
    from make_admin import set_admin
    # báo cáo map xấu
    folder = tempfile.mkdtemp()
    app = create_app(folder)
    def player(name, win=True):
        p = app.test_client()
        p.post("/api/register", json={"name": name, "password": "123456"})
        if win:
            r = p.post("/api/start", json={"kind": "classic", "arg": "0"}).get_json()["run"]
            p.post("/api/finish", json={"run": r, "moves": "r"})
        return p
    owner = player("chu")
    num = owner.post("/api/maps", json={"name": "spam", "rows": ["#####", "#@$.#", "#####"]}).get_json()["id"]
    url, play = f"/api/maps/{num}/report", {"kind": "custom", "arg": num}
    assert owner.post(url, json={}).status_code == 400
    assert player("moi", False).post(url, json={}).status_code == 403
    a, b, c, d = (player(n) for n in ("p1", "p2", "p3", "p4"))
    for p in (a, a, b):
        assert p.post(url, json={}).status_code == 200
    assert a.get("/api/maps").get_json() == [] and len(d.get("/api/maps").get_json()) == 1
    assert c.post(url, json={}).status_code == 200
    assert d.get("/api/maps").get_json() == [] and d.post("/api/start", json=play).status_code == 400
    assert owner.get("/api/maps").get_json()[0]["hidden"] == 1
    set_admin("p4", True, folder + "/sokoban.db")
    assert d.post(f"/api/admin/maps/{num}/hide", json={"hidden": False}).status_code == 200
    for p in (a, b, c):
        assert p.post(url, json={}).status_code == 200
    assert len(d.get("/api/maps").get_json()) == 1        # đã duyệt thì không tự ẩn lại
