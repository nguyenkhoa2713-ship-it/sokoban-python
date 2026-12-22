"""Hàm phụ: dựng màn, font, định dạng giờ."""
import datetime
import os
import pygame
import time
from levelgen import (DIFFICULTY, generate_level)
from levels import (classic_level, load_custom)
from search import (best_solution)


# ============================================================ tạo màn chơi (thread)
def attach_solution(lv, budget=4.0):
    """Gắn lời giải ngắn nhất tìm được làm lời giải sẵn và số bước tham chiếu (par) chấm sao."""
    path = best_solution(lv.grid, lv.targets, lv.player, set(lv.boxes), budget)
    if path:
        lv.solution, lv.par = path, len(path)


def spec_key(spec):
    k = spec["kind"]
    if k == "gen":
        boxes, extra = DIFFICULTY[spec["diff"]]
        return f"gen:{boxes}:{extra}:{spec['n']}"
    if k == "classic":
        return f"classic:{spec['i'] + 1}"
    if k == "custom":
        return "custom:" + os.path.splitext(spec["file"])[0]
    if k == "daily":
        return "daily:" + time.strftime("%Y-%m-%d")
    return "editor"


def make_level(spec):
    k = spec["kind"]
    if k == "gen":
        boxes, extra = DIFFICULTY[spec["diff"]]
        lv = generate_level(spec["n"], boxes, extra)
        lv.name, lv.par = f"Level {spec['n']} · {spec['diff']}", len(lv.solution)
    elif k == "daily":
        lv = generate_level(8, 14, 1, seed_key=datetime.date.today().toordinal())
        lv.name, lv.par = "Thử thách ngày " + time.strftime("%d/%m"), len(lv.solution)
    elif k == "classic":
        lv = classic_level(spec["i"])
        attach_solution(lv)
    elif k == "custom":
        lv = load_custom(spec["file"])
        attach_solution(lv)
    else:                                   # "editor"
        lv = spec["level"]
        if not lv.solution:
            attach_solution(lv)
    lv.key = spec_key(spec)
    return lv


def load_font(size, bold=False):
    """Chọn font có hỗ trợ tiếng Việt (có dấu)."""
    for name in ("segoeui", "arial", "dejavusans", "notosans", "liberationsans", "ubuntu", "helvetica"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, int(size * 1.2))


def fmt_time(sec):
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"
