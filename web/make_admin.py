"""Cấp hoặc thu quyền quản trị, chạy trên máy chủ:  python web/make_admin.py <tên> [--bo]"""
import os, sqlite3, sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sokoban.db")


def set_admin(name, on=True, db_path=DB):
    """True nếu tìm thấy tài khoản. Tài khoản phải được tạo trên web trước."""
    if not os.path.exists(db_path):
        return False
    with sqlite3.connect(db_path) as c:
        return c.execute("UPDATE users SET admin=? WHERE name=?", (int(on), name)).rowcount > 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--bo"]
    if len(args) != 1:
        sys.exit(__doc__)
    on = "--bo" not in sys.argv
    if not set_admin(args[0], on):
        sys.exit("Không tìm thấy tài khoản (hãy tạo tài khoản trên web trước).")
    print(("Đã cấp" if on else "Đã thu") + " quyền quản trị cho", args[0])
