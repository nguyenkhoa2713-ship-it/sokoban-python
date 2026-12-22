"""Admin đặt lại mật khẩu, chạy trên máy chủ:  python web/reset_password.py <tên>"""
import os, secrets, sqlite3, sys

from werkzeug.security import generate_password_hash

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sokoban.db")


def reset(name, db_path=DB):
    """Trả về mật khẩu tạm, hoặc None nếu không có tài khoản. Mọi phiên cũ bị đăng xuất."""
    if not os.path.exists(db_path):
        return None
    temp = secrets.token_urlsafe(9)
    with sqlite3.connect(db_path) as c:
        n = c.execute("UPDATE users SET pw=?, ver=ver+1, recovery=NULL WHERE name=?",
                      (generate_password_hash(temp), name)).rowcount
    return temp if n else None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    temp = reset(sys.argv[1])
    if not temp:
        sys.exit("Không tìm thấy tài khoản.")
    print("Mật khẩu tạm:", temp, "(nhắc người chơi đổi ngay)")
