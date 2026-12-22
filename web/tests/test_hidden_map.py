import tempfile

from app import create_app


def test_hidden_map():
    def play(cl, kind="classic", arg="0"):
        return cl.post("/api/start", json={"kind": kind, "arg": arg}).get_json()


    # ẩn map qua trang quản trị
    boss_dir = tempfile.mkdtemp()
    app = create_app(boss_dir)
    boss, author, other = app.test_client(), app.test_client(), app.test_client()
    for cl, nm in ((boss, "sep"), (author, "tacgia"), (other, "khac")):
        cl.post("/api/register", json={"name": nm, "password": "123456"})
    from make_admin import set_admin
    set_admin("sep", db_path=boss_dir + "/sokoban.db")
    num = author.post("/api/maps", json={"name": "an", "rows": ["@$."]}).get_json()["id"]
    author.post("/api/finish", json={"run": play(author, "custom", str(num))["run"], "moves": "r"})
    boss.post(f"/api/admin/maps/{num}/hide", json={"hidden": True})
    for url in (f"/api/replay/custom:{num}", f"/api/board/custom:{num}"):
        assert other.get(url).status_code == 404 and author.get(url).status_code == 200 and boss.get(url).status_code == 200
