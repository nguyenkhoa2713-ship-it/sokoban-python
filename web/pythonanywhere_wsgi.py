# Dán toàn bộ vào file WSGI trong tab Web của PythonAnywhere, đổi TEN_CUA_BAN.
import os, sys

sys.path.insert(0, "/home/TEN_CUA_BAN/sokoban/web")
os.environ["HTTPS"] = "1"
os.environ["PROXY"] = "1"

from app import create_app  # noqa: E402

application = create_app()
