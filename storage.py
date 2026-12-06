"""Lưu tiến độ + bảng xếp hạng vào ~/.sokoban_py/save.json (ghi nguyên tử, lỗi thì bỏ qua)."""
import json
import os
import tempfile
import time

TOP_N = 10


def save_path():
    d = os.path.join(os.path.expanduser("~"), ".sokoban_py")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "save.json")


def stars_for(moves, par):
    """1-3 sao theo số bước so với số bước tham chiếu (par). par=0 -> chưa chấm."""
    if not par:
        return 0
    if moves <= par * 1.15:
        return 3
    if moves <= par * 1.6:
        return 2
    return 1


class Store:
    def __init__(self, path=None):
        self.path = path or save_path()
        self.data = {"levels": {}, "board": {}}
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.data["levels"] = d.get("levels", {}) or {}
                self.data["board"] = d.get("board", {}) or {}
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    # ---- tiến độ ----
    def best(self, key):
        return self.data["levels"].get(key)       # {"moves":..,"seconds":..,"stars":..} hoặc None

    def stars(self, key):
        b = self.best(key)
        return b.get("stars", 0) if b else 0

    def record(self, key, name, moves, seconds, par, assisted=False):
        """Ghi kết quả một ván thắng. Trả về (kỷ_lục_mới, sao, hạng_trên_bảng|None)."""
        stars = stars_for(moves, par)
        cur = self.data["levels"].get(key)
        new_best = cur is None or moves < cur["moves"]
        if new_best and not assisted:
            self.data["levels"][key] = {"moves": moves, "seconds": round(seconds, 1), "stars": stars}
        elif cur is None:                          # có dùng AI/gợi ý: chỉ đánh dấu đã qua màn
            self.data["levels"][key] = {"moves": moves, "seconds": round(seconds, 1), "stars": 0}
        rank = None
        if not assisted:
            board = self.data["board"].setdefault(key, [])
            board.append({"name": name, "moves": moves, "seconds": round(seconds, 1),
                          "date": time.strftime("%Y-%m-%d")})
            board.sort(key=lambda e: (e["moves"], e["seconds"]))
            del board[TOP_N:]
            for i, e in enumerate(board):
                if e["name"] == name and e["moves"] == moves and e["seconds"] == round(seconds, 1):
                    rank = i + 1
                    break
        self.save()
        return new_best and not assisted, stars, rank

    def leaderboard(self, key):
        return list(self.data["board"].get(key, []))
