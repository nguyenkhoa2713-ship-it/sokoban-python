"""Sao lưu database (an toàn cả khi web đang chạy):  python web/backup.py"""
import os, sqlite3, time

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
src = sqlite3.connect(f"file:{DATA}/sokoban.db?mode=ro", uri=True)
out = os.path.join(DATA, time.strftime("backup-%Y%m%d-%H%M%S.db"))
dst = sqlite3.connect(out)
src.backup(dst)
dst.close()
src.close()
print("Đã lưu:", out)
