"""Sokoban (Group 16) - bản Python/pygame.

Chạy:  python main.py
"""
import os

os.environ.setdefault("SDL_IME_SHOW_UI", "1")   # bộ gõ tiếng Việt hiện cửa sổ gợi ý của hệ điều hành

import datetime
import math
import random
import threading
import time

import pygame

from audio import Audio
from game import TARGET, WALL, Game
from levelgen import DIFFICULTY, generate_level
from levels import (CLASSIC, classic_level, list_custom, load_custom, maps_dir, parse_xsb,
                    save_custom)
from search import ALGOS, best_solution, next_push, run
from storage import Store

TILE_MAX = 48
BOARD = 600                         # vùng bàn cờ (pixel)
BX, BY = 20, 30                     # góc trên-trái vùng bàn cờ
W, H = 900, 660
PX = BX + BOARD + 30                # cột bên phải (panel)
PW = W - PX - 10
MAX_GEN_LEVEL = 20
SCAN_MS = 1300
AI_STEP_MS = 50
AI_TIME = 20.0
HINT_MS = 4000
ANIM_MS = 90

SOURCES = ["Ngẫu nhiên 20×20", "Cổ điển", "Map của tôi"]
DIFFS = list(DIFFICULTY.keys())
MODES = ["Thường", "Giới hạn giờ", "Thử thách ngày", "2 người"]
AI_CHOICES = ["Lời giải sẵn"] + ALGOS
LIMITS = {"name1": 16, "name2": 16, "ename": 20}

# Bảng màu
BG = (17, 24, 39)
PANEL = (31, 41, 55)
TXT = (243, 244, 246)
MUTED = (156, 163, 175)
WALL_O, WALL_I = (74, 85, 104), (45, 55, 72)
RED = (239, 68, 68)
BOX, BOX_L = (180, 83, 9), (120, 53, 15)
BOX_OK, BOX_OK_L = (16, 185, 129), (5, 150, 105)
BLUE, YELLOW, GREEN = (59, 130, 246), (250, 204, 21), (16, 185, 129)
BTN_YELLOW, BTN_BLUE, BTN_RED = (202, 138, 4), (37, 99, 235), (220, 38, 38)
BTN_PURPLE, BTN_GRAY, BTN_DARK, BTN_GREEN = (147, 51, 234), (107, 114, 128), (75, 85, 99), (5, 150, 105)
STAR_ON, STAR_OFF = (250, 204, 21), (75, 85, 99)

GUIDE = [
    ("Mục tiêu", [
        "Đẩy tất cả thùng gỗ (nâu) vào các ô đích (vòng tròn đỏ). Thùng đúng đích chuyển xanh lá.",
        "Chỉ có thể ĐẨY thùng, không thể kéo."]),
    ("Điều khiển", [
        "Mũi tên hoặc W, A, S, D: di chuyển.  Z: tua lại.  R: chơi lại.  Esc: về menu.",
        "H: gợi ý cú đẩy kế tiếp (khoanh thùng, mũi tên hướng đẩy, nét đứt là đường tới ô đứng).  Space: bật/tắt AI.  M: bật/tắt âm thanh."]),
    ("Chế độ", [
        "Thường: chơi tự do, được chấm 1-3 sao theo số bước so với lời giải tham chiếu.",
        "Giới hạn giờ: phải xong trước khi hết giờ.  Thử thách ngày: cùng một map cho mọi người trong ngày.",
        "2 người: lần lượt từng người chơi cùng một map, ít bước hơn thắng (không dùng AI/gợi ý)."]),
    ("AI & thuật toán", [
        "Nút Thuật toán đổi giữa: Lời giải sẵn, A*, A* nhanh, BFS, DFS, UCS, Greedy, IDA*, Hill Climbing,",
        "Annealing, Q-learning (chỉ map rất nhỏ). Sau khi chạy hiện số nút đã mở và thời gian.",
        "Nút Vùng tìm kiếm tô màu các ô mà thuật toán đã thử đặt thùng vào (càng đậm càng nhiều).",
        "Dùng AI hoặc gợi ý thì ván không được tính kỷ lục/bảng xếp hạng."]),
    ("Soạn map", [
        "Vẽ map trong Soạn map, bấm Kiểm tra để xem có giải được không, Chơi thử, rồi Lưu.",
        "Map lưu dạng .xsb trong thư mục " + "~/.sokoban_py/maps (có thể thêm file .xsb của bạn vào đó)."]),
]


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


class App:
    EN, ET, EX, EY = 12, 40, 20, 60          # kích thước lưới/ô/vị trí của trình soạn map

    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("Sokoban - Group 16")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.f_xs, self.f_s, self.f_m = load_font(13), load_font(15), load_font(18)
        self.f_b, self.f_l, self.f_xl = load_font(20, True), load_font(30, True), load_font(60, True)
        self.audio = Audio(pygame)
        self.store = Store()

        self.scene, self.overlay = "menu", None
        self.buttons, self.inputs = [], []

        # ---- cài đặt menu ----
        self.texts = {"name1": "Người chơi 1", "name2": "Người chơi 2", "ename": "map_cua_toi"}
        self.active, self.ime_text = None, ""
        self.src_i, self.diff_i, self.mode_i = 0, 1, 0
        self.gen_n, self.cls_i, self.cus_i = 1, 0, 0
        self.menu_msg = ""

        # ---- ván chơi ----
        self.spec, self.game = None, None
        self.gen_token, self.gen_result = 0, None
        self.t_start, self.t_end, self.time_limit = 0, None, None
        self.win_at, self.win_info, self.assisted = None, None, False
        self.turn, self.duo_results = 1, []
        self.seen_serial, self.anim = 0, None

        # ---- AI / gợi ý ----
        self.algo_i = 0
        self.ai_phase, self.ai_job, self.ai_t0, self.ai_last = None, None, 0, 0
        self.ai_plan, self.ai_msg, self.scan_lines = [], "", []
        self.heat, self.show_heat = None, False
        self.hint, self.hint_job = None, None

        # ---- trình soạn map ----
        self.ed_walls, self.ed_targets, self.ed_boxes, self.ed_player = set(), set(), set(), None
        self.ed_tool, self.ed_msg, self.ed_solution, self.ed_job, self.ed_idx = "wall", "", None, None, 0

        pygame.key.set_repeat(160, 70)
        pygame.key.start_text_input()

    # =================================================================== tiện ích
    def now(self):
        return pygame.time.get_ticks()

    def elapsed(self):
        end = self.t_end if self.t_end is not None else self.now()
        return (end - self.t_start) / 1000.0

    def player_name(self):
        n = self.texts["name1" if self.turn == 1 else "name2"].strip()
        return n or "Vô danh"

    def commit_ime(self):
        if self.ime_text and self.active:
            self.texts[self.active] = (self.texts[self.active] + self.ime_text)[:LIMITS[self.active]]
        self.ime_text = ""

    def set_active(self, key):
        self.commit_ime()
        self.active = key

    def wrap(self, text, font, width):
        lines, cur = [], ""
        for w in text.split():
            t = (cur + " " + w).strip()
            if font.size(t)[0] <= width:
                cur = t
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def click(self):
        self.audio.play("click")

    # ================================================================ chọn màn
    def build_spec(self):
        mode = MODES[self.mode_i]
        if mode == "Thử thách ngày":
            return {"kind": "daily"}
        if self.src_i == 0:
            return {"kind": "gen", "n": self.gen_n, "diff": DIFFS[self.diff_i]}
        if self.src_i == 1:
            return {"kind": "classic", "i": self.cls_i}
        files = list_custom()
        if not files:
            return None
        return {"kind": "custom", "file": files[self.cus_i % len(files)]}

    def level_step(self, delta):
        if MODES[self.mode_i] == "Thử thách ngày":
            return
        if self.src_i == 0:
            self.gen_n = min(MAX_GEN_LEVEL, max(1, self.gen_n + delta))
        elif self.src_i == 1:
            self.cls_i = min(len(CLASSIC) - 1, max(0, self.cls_i + delta))
        else:
            n = len(list_custom())
            if n:
                self.cus_i = (self.cus_i + delta) % n

    def level_label(self):
        if MODES[self.mode_i] == "Thử thách ngày":
            return "Hôm nay " + time.strftime("%d/%m/%Y")
        if self.src_i == 0:
            return f"Level {self.gen_n}"
        if self.src_i == 1:
            return f"{self.cls_i + 1}. {CLASSIC[self.cls_i][0]}"
        files = list_custom()
        return os.path.splitext(files[self.cus_i % len(files)])[0] if files else "(chưa có map)"

    # ============================================================ vòng đời ván
    def start_game(self):
        spec = self.build_spec()
        if spec is None:
            self.menu_msg = "Chưa có map nào. Hãy bấm 'Soạn map' để tạo map đầu tiên."
            return
        self.set_active(None)
        self.menu_msg = ""
        self.turn, self.duo_results = 1, []
        self.begin(spec)

    def begin(self, spec):
        self.stop_ai()
        self.spec = spec
        self.game, self.hint, self.hint_job, self.anim = None, None, None, None
        self.scene, self.overlay = "game", "loading"
        self.win_at = self.win_info = None
        self.gen_token += 1
        token, self.gen_result = self.gen_token, None

        def work():
            try:
                res = ("ok", make_level(spec))
            except Exception as e:          # noqa: BLE001 - hiển thị lỗi cho người chơi
                res = ("err", str(e))
            if token == self.gen_token:
                self.gen_result = res
        threading.Thread(target=work, daemon=True).start()

    def set_game(self, lv):
        self.game = Game(lv)
        self.seen_serial, self.anim = self.game.serial, None
        self.restart_clock()
        self.ai_msg, self.heat, self.hint, self.hint_job = "", None, None, None
        self.show_heat = False
        if MODES[self.mode_i] == "Giới hạn giờ" and self.spec["kind"] != "editor":
            self.time_limit = max(45, int(len(lv.solution) * 0.6)) if lv.solution else 180
        else:
            self.time_limit = None

    def restart_clock(self):
        self.t_start, self.t_end = self.now(), None
        self.win_at, self.win_info, self.assisted = None, None, False

    def go_menu(self):
        self.stop_ai()
        self.gen_token += 1
        self.overlay, self.game = None, None
        self.scene = "editor" if (self.spec and self.spec["kind"] == "editor") else "menu"

    def has_next(self):
        s = self.spec
        if not s or MODES[self.mode_i] == "2 người":
            return False
        if s["kind"] == "gen":
            return s["n"] < MAX_GEN_LEVEL
        if s["kind"] == "classic":
            return s["i"] < len(CLASSIC) - 1
        if s["kind"] == "custom":
            files = list_custom()
            return s["file"] in files and files.index(s["file"]) < len(files) - 1
        return False

    def next_level(self):
        s = dict(self.spec)
        if s["kind"] == "gen":
            s["n"] += 1
            self.gen_n = s["n"]
        elif s["kind"] == "classic":
            s["i"] += 1
            self.cls_i = s["i"]
        elif s["kind"] == "custom":
            files = list_custom()
            self.cus_i = files.index(s["file"]) + 1
            s["file"] = files[self.cus_i]
        self.begin(s)

    def reset_level(self):
        if not self.game:
            return
        self.stop_ai()
        self.game.reset()
        self.seen_serial, self.anim, self.hint, self.heat = self.game.serial, None, None, None
        self.ai_msg = ""
        self.restart_clock()
        self.overlay = None

    def undo(self):
        if self.game and self.game.undo():
            self.stop_ai()
            self.audio.play("undo")

    # ================================================================== AI / gợi ý
    def toggle_ai(self):
        if not self.game or self.game.won or self.overlay or MODES[self.mode_i] == "2 người":
            return
        if self.ai_phase:
            self.stop_ai()
        else:
            self.start_ai()

    def start_ai(self):
        g = self.game
        self.assisted = True
        algo = AI_CHOICES[self.algo_i]
        job = {"done": False, "plan": None, "res": None, "cancel": False, "note": ""}
        self.ai_job, self.ai_phase, self.ai_t0 = job, "scan", self.now()
        self.ai_msg = f"AI ({algo}): đang quét lộ trình..."
        boxes, targets = list(g.boxes), g.level.targets
        self.scan_lines = [(random.choice(boxes), random.choice(targets)) for _ in range(15)]
        if algo == "Lời giải sẵn":
            if not g.deviated and g.level.solution:
                job["plan"], job["done"] = list(g.level.solution[g.plan_index:]), True
                job["note"] = f"Lời giải sẵn ({len(job['plan'])} bước)"
                return
            algo = "A* nhanh"
            job["note"] = "Đã đi lệch lời giải sẵn -> dùng A* nhanh. "
        lv, player, bx = g.level, g.player, set(g.boxes)

        def work():
            res = run(algo, lv.grid, lv.targets, player, bx, max_nodes=10 ** 6,
                      time_limit=AI_TIME, cancel=lambda: job["cancel"])
            job["res"], job["plan"], job["done"] = res, res.path, True
        threading.Thread(target=work, daemon=True).start()

    def stop_ai(self):
        if self.ai_job:
            self.ai_job["cancel"] = True
        self.ai_phase, self.ai_job, self.ai_plan, self.scan_lines = None, None, [], []

    def cycle_algo(self):
        self.algo_i = (self.algo_i + 1) % len(AI_CHOICES)
        self.stop_ai()
        self.click()

    def request_hint(self):
        g = self.game
        if not g or g.won or self.overlay or MODES[self.mode_i] == "2 người":
            return
        self.assisted = True
        sol = g.level.solution
        if not g.deviated and sol and g.plan_index < len(sol):
            info = next_push(g.player, g.boxes, sol[g.plan_index:])
            if info:
                self.hint = (info, self.now() + HINT_MS)
                return
        lv, player, bx = g.level, g.player, set(g.boxes)
        job = {"done": False, "info": None, "player": player, "boxes": bx, "cancel": False}
        self.hint_job = job
        self.ai_msg = "Đang tìm gợi ý..."

        def work():
            res = run("A* nhanh", lv.grid, lv.targets, player, bx, max_nodes=10 ** 6, time_limit=8.0,
                      cancel=lambda: job["cancel"])
            job["info"] = next_push(player, bx, res.path) if res.path else None
            job["done"] = True
        threading.Thread(target=work, daemon=True).start()

    # ===================================================================== update
    def update(self):
        now = self.now()
        if self.overlay == "loading" and self.gen_result is not None:
            kind, val = self.gen_result
            self.gen_result = None
            if kind == "ok":
                self.set_game(val)
                self.overlay = None
            else:
                self.menu_msg = "Không tải được map: " + val
                self.overlay = None
                self.go_menu()
        if self.scene == "editor":
            self.update_editor()
        g = self.game
        if not g or self.scene != "game":
            return

        # hiệu ứng + âm thanh theo từng bước đi
        if g.serial != self.seen_serial:
            self.seen_serial = g.serial
            lm = g.last_move
            if lm:
                dur = 40 if self.ai_phase == "run" else ANIM_MS
                self.anim = {"t0": now, "p": lm[0], "bf": lm[1], "bt": lm[2], "dur": dur}
                if lm[2] is not None:
                    self.audio.play("place" if g.level.grid[lm[2][1]][lm[2][0]] == TARGET else "push")
                else:
                    self.audio.play("move")
            else:
                self.anim = None

        # AI
        if self.ai_phase == "scan" and self.ai_job["done"] and now - self.ai_t0 >= SCAN_MS:
            job = self.ai_job
            res, plan = job["res"], job["plan"]
            self.scan_lines = []
            if res is not None:
                self.heat = res.heat or None
            if not plan:
                self.ai_msg = job["note"] + (res.summary() if res else "AI: Không tìm thấy lộ trình!")
                self.stop_ai()
            else:
                self.ai_msg = job["note"] + (res.summary() if res else "")
                self.ai_msg = self.ai_msg.strip() or f"AI: Tìm thấy lộ trình ({len(plan)} bước)"
                self.ai_plan, self.ai_phase, self.ai_last = list(plan), "run", now
        elif self.ai_phase == "run" and now - self.ai_last >= AI_STEP_MS:
            self.ai_last = now
            if g.won or not self.ai_plan:
                self.stop_ai()
            else:
                dx, dy = self.ai_plan.pop(0)
                g.move(dx, dy)

        # gợi ý
        if self.hint_job and self.hint_job["done"]:
            job, self.hint_job = self.hint_job, None
            if job["player"] != g.player or job["boxes"] != set(g.boxes):
                self.ai_msg = ""                                  # người chơi đã đi tiếp: bỏ gợi ý cũ
            elif job["info"]:
                self.hint, self.ai_msg = (job["info"], now + HINT_MS), ""
            else:
                self.ai_msg = "Không tìm được gợi ý từ vị trí này (thử Tua lại)."
        if self.hint and now > self.hint[1]:
            self.hint = None

        # thắng / hết giờ
        if g.won and self.win_at is None:
            self.on_win(now)
        if g.won and self.overlay is None and now - self.win_at >= 300:
            self.overlay = self.after_win_overlay()
        if (self.time_limit and not g.won and self.t_end is None and self.overlay is None
                and self.elapsed() >= self.time_limit):
            self.t_end = now
            self.stop_ai()
            self.audio.play("lose")
            self.overlay = "lose"

    def on_win(self, now):
        g = self.game
        self.win_at, self.t_end = now, now
        self.stop_ai()
        self.hint = None
        self.audio.play("win")
        secs = self.elapsed()
        if MODES[self.mode_i] == "2 người":
            self.duo_results.append((self.player_name(), g.moves, secs))
            return
        new_best, stars, rank = self.store.record(g.level.key, self.player_name(), g.moves, secs,
                                                  g.level.par, self.assisted)
        self.win_info = {"new_best": new_best, "stars": stars, "rank": rank, "secs": secs}

    def after_win_overlay(self):
        if MODES[self.mode_i] == "2 người":
            return "handoff" if self.turn == 1 else "duel"
        return "win"

    # ================================================================= sự kiện
    def human_move(self, dx, dy):
        g = self.game
        if g and not g.won and self.overlay is None and self.scene == "game":
            self.stop_ai()
            self.hint = None
            self.ai_msg = ""
            g.move(dx, dy)

    def on_key(self, e):
        k = e.key
        if self.active:
            if k == pygame.K_BACKSPACE and not self.ime_text:
                self.texts[self.active] = self.texts[self.active][:-1]
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                self.set_active(None)
            return
        if k == pygame.K_m:
            self.audio.toggle_mute()
            return
        if self.overlay in ("loading", "guide", "board") and k == pygame.K_ESCAPE:
            if self.overlay != "loading":
                self.overlay = None
            return
        if self.scene == "menu":
            if self.overlay:
                return
            if k == pygame.K_LEFT:
                self.level_step(-1)
            elif k == pygame.K_RIGHT:
                self.level_step(1)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.start_game()
            return
        if self.scene == "editor":
            if k == pygame.K_ESCAPE and not self.overlay:
                self.scene = "menu"
            return
        # ---- đang chơi ----
        if self.overlay in ("loading", "guide"):
            return
        if k in (pygame.K_UP, pygame.K_w):
            self.human_move(0, -1)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.human_move(0, 1)
        elif k in (pygame.K_LEFT, pygame.K_a):
            self.human_move(-1, 0)
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.human_move(1, 0)
        elif self.overlay is None:
            if k == pygame.K_z:
                self.undo()
            elif k == pygame.K_h:
                self.request_hint()
            elif k == pygame.K_SPACE:
                self.toggle_ai()
            elif k == pygame.K_r:
                self.reset_level()
            elif k == pygame.K_ESCAPE:
                self.go_menu()
        elif k == pygame.K_ESCAPE:
            self.go_menu()

    def on_click(self, pos):
        for rect, action, enabled in reversed(self.buttons):
            if rect.collidepoint(pos):
                if enabled:
                    self.audio.play("click")
                    action()
                return
        for rect, key in self.inputs:
            if rect.collidepoint(pos):
                self.set_active(key)
                return
        self.set_active(None)

    # ================================================================== vẽ: tiện ích
    def text(self, s, font, color, pos, anchor="topleft"):
        img = font.render(s, True, color)
        r = img.get_rect(**{anchor: pos})
        self.screen.blit(img, r)
        return r

    def button(self, rect, label, color, action, enabled=True, font=None):
        rect = pygame.Rect(rect)
        hover = enabled and rect.collidepoint(pygame.mouse.get_pos())
        c = color if enabled else BTN_GRAY
        if hover:
            c = tuple(min(255, v + 25) for v in c)
        pygame.draw.rect(self.screen, c, rect, border_radius=8)
        self.text(label, font or self.f_b, (255, 255, 255) if enabled else (209, 213, 219),
                  rect.center, "center")
        self.buttons.append((rect, action, enabled))

    def seg(self, x, y, w, options, current, setter, enabled=True, h=34):
        bw = w // len(options)
        for i, opt in enumerate(options):
            self.button((x + i * bw, y, bw - 4, h), opt, BTN_YELLOW if i == current else BTN_DARK,
                        (lambda i=i: setter(i)), enabled, self.f_s)

    def input_box(self, rect, key, placeholder=""):
        rect = pygame.Rect(rect)
        pygame.draw.rect(self.screen, BG, rect, border_radius=6)
        act = self.active == key
        pygame.draw.rect(self.screen, YELLOW if act else BTN_DARK, rect, 2, border_radius=6)
        txt = self.texts[key]
        if not txt and not act and not self.ime_text:
            self.text(placeholder, self.f_m, MUTED, (rect.x + 12, rect.centery), "midleft")
        r = self.text(txt, self.f_m, TXT, (rect.x + 12, rect.centery), "midleft")
        if act and self.ime_text:                  # chữ đang gõ dở của bộ gõ: màu vàng, gạch chân
            r2 = self.text(self.ime_text, self.f_m, YELLOW, r.midright, "midleft")
            pygame.draw.line(self.screen, YELLOW, r2.bottomleft, r2.bottomright, 1)
            r = r2
        if act:
            if self.now() // 500 % 2 == 0:
                self.text("|", self.f_m, TXT, r.midright, "midleft")
            pygame.key.set_text_input_rect(rect)
        self.inputs.append((rect, key))

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        pygame.draw.polygon(self.screen, color, pts)

    def stars_row(self, cx, cy, n, r=14):
        for i in range(3):
            self.star(cx + (i - 1) * (r * 2.3), cy, r, STAR_ON if i < n else STAR_OFF)

    # ================================================================== vẽ: menu
    def draw_menu(self):
        s = self.screen
        card = pygame.Rect(130, 14, 640, 632)
        pygame.draw.rect(s, PANEL, card, border_radius=16)
        L, WID = card.x + 36, card.w - 72
        self.text("SOKOBAN", self.f_xl, YELLOW, (W // 2, 62), "center")
        self.text("Group 16", self.f_m, MUTED, (W // 2, 104), "center")

        duo = MODES[self.mode_i] == "2 người"
        self.text("Tên người chơi:" if not duo else "Người chơi 1:", self.f_m, TXT, (L, 128))
        self.input_box((L, 152, 270 if duo else 300, 36), "name1", "Nhập tên...")
        if duo:
            self.text("Người chơi 2:", self.f_m, TXT, (L + 294, 128))
            self.input_box((L + 294, 152, WID - 294, 36), "name2", "Nhập tên...")

        daily = MODES[self.mode_i] == "Thử thách ngày"
        self.text("Nguồn map:", self.f_m, TXT, (L, 202))
        self.seg(L, 226, WID, SOURCES, self.src_i, lambda i: setattr(self, "src_i", i), not daily)
        self.text("Độ khó (map ngẫu nhiên):", self.f_m, TXT, (L, 272))
        self.seg(L, 296, WID, DIFFS, self.diff_i, lambda i: setattr(self, "diff_i", i),
                 self.src_i == 0 and not daily)
        self.text("Chế độ:", self.f_m, TXT, (L, 342))
        self.seg(L, 366, WID, MODES, self.mode_i, lambda i: setattr(self, "mode_i", i))

        self.button((L, 420, 50, 42), "−", BTN_DARK, lambda: self.level_step(-1), not daily)
        self.text(self.level_label(), self.f_l, YELLOW, (card.centerx, 441), "center")
        self.button((L + WID - 50, 420, 50, 42), "+", BTN_DARK, lambda: self.level_step(1), not daily)

        key = None
        spec = self.build_spec()
        if spec:
            key = spec_key(spec)
            b = self.store.best(key)
            if b:
                msg = f"Kỷ lục: {b['moves']} bước · {fmt_time(b['seconds'])}"
                r = self.text(msg, self.f_s, MUTED, (card.centerx - 30, 480), "center")
                for i in range(3):
                    self.star(r.right + 22 + i * 24, 480, 9, STAR_ON if i < b.get("stars", 0) else STAR_OFF)
            else:
                self.text("Chưa có kỷ lục", self.f_s, MUTED, (card.centerx, 480), "center")
        self.button((L, 500, WID, 52), "BẮT ĐẦU CHƠI", BTN_YELLOW, self.start_game, spec is not None)

        bw = (WID - 24) // 4
        row = [("Hướng dẫn", lambda: setattr(self, "overlay", "guide")),
               ("Xếp hạng", lambda: setattr(self, "overlay", "board")),
               ("Soạn map", lambda: setattr(self, "scene", "editor")),
               ("Âm: Tắt" if not self.audio.muted else "Âm: Bật", self.audio.toggle_mute)]
        for i, (lab, act) in enumerate(row):
            self.button((L + i * (bw + 8), 566, bw, 40), lab, BTN_DARK, act, True, self.f_s)
        if self.menu_msg:
            for i, ln in enumerate(self.wrap(self.menu_msg, self.f_s, WID)[:2]):
                self.text(ln, self.f_s, RED, (card.centerx, 622 + i * 16), "center")
        self.menu_key = key

    # ================================================================ vẽ: bàn cờ
    def board_geometry(self, n):
        tile = min(TILE_MAX, BOARD // n)
        side = tile * n
        return tile, BX + (BOARD - side) // 2, BY + (BOARD - side) // 2

    def draw_board(self):
        s, g = self.screen, self.game
        grid = g.level.grid
        n = len(grid)
        T, ox, oy = self.board_geometry(n)
        now = self.now()
        pygame.draw.rect(s, (26, 32, 44), (ox, oy, n * T, n * T))
        for y in range(n):
            for x in range(n):
                r = pygame.Rect(ox + x * T, oy + y * T, T, T)
                v = grid[y][x]
                if v == WALL:
                    pygame.draw.rect(s, WALL_O, r)
                    pygame.draw.rect(s, WALL_I, r.inflate(-4, -4))
                elif v == TARGET:
                    ov = pygame.Surface((T, T), pygame.SRCALPHA)
                    ov.fill((*RED, 51))
                    s.blit(ov, r)
                    pygame.draw.rect(s, RED, r.inflate(-T // 2, -T // 2), 2)
                    pygame.draw.circle(s, RED, r.center, max(3, T // 8))
                else:
                    pygame.draw.rect(s, (40, 47, 60), r, 1)

        if self.show_heat and self.heat:
            mx = max(self.heat.values())
            for (x, y), c in self.heat.items():
                if grid[y][x] != WALL:
                    ov = pygame.Surface((T, T), pygame.SRCALPHA)
                    ov.fill((255, 140, 0, int(40 + 150 * c / mx)))
                    s.blit(ov, (ox + x * T, oy + y * T))

        a = self.anim
        t = 1.0
        if a:
            t = min(1.0, (now - a["t0"]) / a["dur"])
            if t >= 1.0:
                self.anim = a = None
        e = t * t * (3 - 2 * t)

        def lerp(p0, p1):
            return (p0[0] + (p1[0] - p0[0]) * e, p0[1] + (p1[1] - p0[1]) * e)

        for bx, by in g.boxes:
            fx, fy = bx, by
            if a and a["bt"] == (bx, by) and a["bf"]:
                fx, fy = lerp(a["bf"], a["bt"])
            ok = grid[by][bx] == TARGET and (not a or a["bt"] != (bx, by) or t >= 1)
            r = pygame.Rect(int(ox + fx * T + 2), int(oy + fy * T + 2), T - 4, T - 4)
            pygame.draw.rect(s, BOX_OK if ok else BOX, r)
            line = BOX_OK_L if ok else BOX_L
            pygame.draw.line(s, line, r.topleft, r.bottomright, 2)
            pygame.draw.line(s, line, r.topright, r.bottomleft, 2)
            pygame.draw.rect(s, line, r, 2)

        if self.ai_phase == "scan":
            for (p0, p1) in self.scan_lines:
                self.dashed_line((ox + p0[0] * T + T // 2, oy + p0[1] * T + T // 2),
                                 (ox + p1[0] * T + T // 2, oy + p1[1] * T + T // 2), YELLOW)
            sy = (math.sin(now / 1000 * 5) + 1) / 2 * (n * T)
            pygame.draw.rect(s, GREEN, (ox, oy + sy - 1, n * T, 3))

        pxy = lerp(a["p"], g.player) if a else g.player
        cx, cy = ox + pxy[0] * T + T // 2, oy + pxy[1] * T + T // 2
        rad = T // 2 - max(3, T // 8)
        pygame.draw.circle(s, BLUE, (int(cx), int(cy)), rad)
        eo = max(3, T // 7)
        for ex in (-eo, eo):
            pygame.draw.circle(s, (255, 255, 255), (int(cx + ex), int(cy - eo)), max(2, T // 10))
            pygame.draw.circle(s, (0, 0, 0), (int(cx + ex), int(cy - eo)), max(1, T // 20))

        if self.hint:
            (cells, (hbx, hby), (dx, dy)), _ = self.hint
            ctr = lambda c: (ox + c[0] * T + T // 2, oy + c[1] * T + T // 2)
            for c0, c1 in zip(cells, cells[1:]):                  # đường đi bộ tới ô đứng
                self.dashed_line(ctr(c0), ctr(c1), YELLOW)
            pygame.draw.rect(s, YELLOW, pygame.Rect(ox + hbx * T, oy + hby * T, T, T).inflate(-2, -2), 3)
            hx, hy = ctr((hbx, hby))                              # mũi tên hướng đẩy ngay trên thùng
            pulse = 0.85 + 0.15 * math.sin(now / 120)
            tipd, based = T * 0.95 * pulse, T * 0.55
            tip, base = (hx + dx * tipd, hy + dy * tipd), (hx + dx * based, hy + dy * based)
            px_, py_ = -dy * T * 0.22, dx * T * 0.22
            pts = [tip, (base[0] + px_, base[1] + py_), (base[0] - px_, base[1] - py_)]
            pygame.draw.polygon(s, YELLOW, pts)
            pygame.draw.polygon(s, (0, 0, 0), pts, 2)
        pygame.draw.rect(s, WALL_O, (ox - 2, oy - 2, n * T + 4, n * T + 4), 2)

    def dashed_line(self, a, b, color, dash=5):
        x1, y1 = a
        x2, y2 = b
        dist = math.hypot(x2 - x1, y2 - y1)
        if dist == 0:
            return
        n = max(1, int(dist // dash))
        for i in range(0, n, 2):
            t1, t2 = i / n, min(1, (i + 1) / n)
            pygame.draw.line(self.screen, color, (x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1),
                             (x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2), 3)

    # ================================================================ vẽ: màn chơi
    def draw_game(self):
        g = self.game
        if g:
            self.draw_board()
        mode = MODES[self.mode_i]
        name = g.level.name if g else (self.spec or {}).get("kind", "")
        y = 24
        for ln in self.wrap(name, self.f_b, PW)[:2]:
            self.text(ln, self.f_b, YELLOW, (PX, y))
            y += 26
        self.text(self.player_name(), self.f_m, TXT, (PX, y + 2))
        y += 30
        tag = mode if mode != "2 người" else f"2 người · Lượt {self.turn}/2"
        self.text(tag, self.f_s, MUTED, (PX, y))
        y += 22
        if g:
            self.text(f"Bước: {g.moves}   Thùng: {g.boxes_on_target()}/{len(g.boxes)}", self.f_m, TXT, (PX, y))
            y += 26
            tcol = TXT
            if self.time_limit:
                left = self.time_limit - self.elapsed()
                label = f"Còn lại: {fmt_time(left)}"
                tcol = RED if left < 10 else TXT
            else:
                label = f"Thời gian: {fmt_time(self.elapsed())}"
            self.text(label, self.f_m, tcol, (PX, y))
            y += 28
            for ln in self.wrap(self.ai_msg, self.f_xs, PW)[:5]:
                self.text(ln, self.f_xs, GREEN, (PX, y))
                y += 16

        busy = self.overlay is not None
        duo = mode == "2 người"
        has = bool(g) and not busy
        by = 356
        bh, gap = 38, 6
        algo = AI_CHOICES[self.algo_i]
        rows = [
            ("Tua lại (Z)", BTN_PURPLE, self.undo, has and g.can_undo()),
            ("Gợi ý (H)", BTN_GREEN, self.request_hint, has and not g.won and not duo),
            ("Dừng AI" if self.ai_phase else "Chạy AI (Space)", BTN_RED if self.ai_phase else BTN_BLUE,
             self.toggle_ai, has and not g.won and not duo),
            ("Thuật toán: " + algo, BTN_DARK, self.cycle_algo, has and not duo),
            ("Vùng tìm kiếm: " + ("Bật" if self.show_heat else "Tắt"), BTN_DARK,
             lambda: setattr(self, "show_heat", not self.show_heat), has and bool(self.heat)),
            ("Chơi lại (R)", BTN_DARK, self.reset_level, has),
            ("Quay lại" if (self.spec and self.spec["kind"] == "editor") else "Menu (Esc)", BTN_DARK,
             self.go_menu, True),
        ]
        for i, (lab, col, act, en) in enumerate(rows):
            self.button((PX, by + i * (bh + gap), PW, bh), lab, col, act, en,
                        self.f_s if len(lab) > 16 else self.f_m)

    # ============================================================== vẽ: lớp phủ
    def draw_overlay(self):
        s = self.screen
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        s.blit(shade, (0, 0))
        self.buttons, self.inputs = [], []        # chặn click xuyên qua lớp phủ
        ov = self.overlay
        if ov == "loading":
            self.text("Đang quy hoạch Map...", self.f_l, TXT, (W // 2, H // 2), "center")
        elif ov == "guide":
            self.draw_guide()
        elif ov == "board":
            self.draw_board_overlay()
        elif ov == "win":
            self.draw_win()
        elif ov == "lose":
            self.card_overlay("HẾT GIỜ!", RED, [("Bạn chưa kịp hoàn thành màn này.", MUTED)],
                              [("Thử lại", BTN_BLUE, self.reset_level), ("Menu", BTN_DARK, self.go_menu)])
        elif ov == "handoff":
            r = self.duo_results[-1]
            nxt = self.texts["name2"].strip() or "Người chơi 2"
            self.card_overlay("ĐỔI LƯỢT", YELLOW,
                              [(f"{r[0]}: {r[1]} bước · {fmt_time(r[2])}", TXT),
                               (f"Tới lượt {nxt}!", MUTED)],
                              [("Sẵn sàng", BTN_GREEN, self.start_turn_two)])
        elif ov == "duel":
            self.draw_duel()

    def card_overlay(self, title, color, lines, buttons, h=280):
        box = pygame.Rect(W // 2 - 230, H // 2 - h // 2, 460, h)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=16)
        self.text(title, self.f_l, color, (box.centerx, box.y + 46), "center")
        y = box.y + 100
        for txt, col in lines:
            self.text(txt, self.f_m, col, (box.centerx, y), "center")
            y += 30
        n = len(buttons)
        bw = (box.w - 40 - 10 * (n - 1)) // n
        for i, (lab, col, act) in enumerate(buttons):
            self.button((box.x + 20 + i * (bw + 10), box.bottom - 70, bw, 50), lab, col, act)

    def draw_win(self):
        info, g = self.win_info or {}, self.game
        box = pygame.Rect(W // 2 - 240, H // 2 - 190, 480, 380)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=16)
        self.text("CHIẾN THẮNG!", self.f_l, YELLOW, (box.centerx, box.y + 44), "center")
        self.text(f"Tuyệt đỉnh, {self.player_name()}!", self.f_b, TXT, (box.centerx, box.y + 88), "center")
        self.text(f"{g.moves} bước · {fmt_time(info.get('secs', 0))}", self.f_m, MUTED,
                  (box.centerx, box.y + 120), "center")
        if self.assisted:
            self.text("Đã dùng AI/gợi ý: không tính kỷ lục", self.f_s, RED, (box.centerx, box.y + 188), "center")
        elif g.level.par:
            self.stars_row(box.centerx, box.y + 160, info.get("stars", 0), 18)
            extra = []
            if info.get("new_best"):
                extra.append("Kỷ lục mới!")
            if info.get("rank"):
                extra.append(f"Hạng {info['rank']} trên bảng xếp hạng")
            self.text(" · ".join(extra) if extra else f"Tham chiếu: {g.level.par} bước", self.f_s, GREEN,
                      (box.centerx, box.y + 196), "center")
        btns = []
        if self.has_next():
            btns.append(("Tiếp Theo", BTN_BLUE, self.next_level))
        btns += [("Chơi lại", BTN_DARK, self.reset_level), ("Menu", BTN_DARK, self.go_menu)]
        bw = (box.w - 40 - 10 * (len(btns) - 1)) // len(btns)
        for i, (lab, col, act) in enumerate(btns):
            self.button((box.x + 20 + i * (bw + 10), box.bottom - 70, bw, 50), lab, col, act)

    def start_turn_two(self):
        self.turn = 2
        self.game.reset()
        self.seen_serial, self.anim = self.game.serial, None
        self.restart_clock()
        self.overlay = None

    def duo_again(self):
        self.turn, self.duo_results = 1, []
        self.reset_level()

    def draw_duel(self):
        (n1, m1, t1), (n2, m2, t2) = self.duo_results[0], self.duo_results[1]
        if (m1, t1) < (m2, t2):
            res, col = f"{n1} thắng!", GREEN
        elif (m2, t2) < (m1, t1):
            res, col = f"{n2} thắng!", GREEN
        else:
            res, col = "Hòa!", YELLOW
        self.card_overlay("KẾT QUẢ", col,
                          [(res, col), (f"{n1}: {m1} bước · {fmt_time(t1)}", TXT),
                           (f"{n2}: {m2} bước · {fmt_time(t2)}", TXT)],
                          [("Đấu lại", BTN_BLUE, self.duo_again), ("Menu", BTN_DARK, self.go_menu)], 320)

    def draw_guide(self):
        box = pygame.Rect(W // 2 - 400, 30, 800, 600)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=16)
        self.text("Hướng dẫn chơi", self.f_l, YELLOW, (box.x + 30, box.y + 16))
        y = box.y + 66
        for title, lines in GUIDE:
            self.text(title, self.f_b, TXT, (box.x + 30, y))
            y += 28
            for ln in lines:
                self.text(ln, self.f_s, MUTED, (box.x + 44, y))
                y += 21
            y += 8
        self.button((box.centerx - 90, box.bottom - 56, 180, 44), "Đã hiểu!", BTN_YELLOW,
                    lambda: setattr(self, "overlay", None))

    def draw_board_overlay(self):
        key = getattr(self, "menu_key", None) or "-"
        spec = self.build_spec()
        title = "Bảng xếp hạng"
        box = pygame.Rect(W // 2 - 330, 50, 660, 560)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=16)
        self.text(title, self.f_l, YELLOW, (box.x + 30, box.y + 16))
        sub = self.level_label() if spec else ""
        self.text(sub, self.f_m, MUTED, (box.x + 30, box.y + 58))
        rows = self.store.leaderboard(key) if spec else []
        y = box.y + 100
        for h, x in (("#", 30), ("Tên", 80), ("Bước", 330), ("Thời gian", 420), ("Ngày", 520)):
            self.text(h, self.f_s, MUTED, (box.x + x, y))
        y += 28
        if not rows:
            self.text("Chưa có ai trên bảng. Hãy chơi không dùng AI/gợi ý để ghi tên!", self.f_s, MUTED,
                      (box.x + 30, y + 10))
        for i, e in enumerate(rows):
            col = YELLOW if i == 0 else TXT
            self.text(str(i + 1), self.f_m, col, (box.x + 30, y))
            self.text(e["name"][:16], self.f_m, col, (box.x + 80, y))
            self.text(str(e["moves"]), self.f_m, col, (box.x + 330, y))
            self.text(fmt_time(e["seconds"]), self.f_m, col, (box.x + 420, y))
            self.text(e.get("date", ""), self.f_s, MUTED, (box.x + 520, y + 2))
            y += 32
        self.button((box.centerx - 90, box.bottom - 56, 180, 44), "Đóng", BTN_YELLOW,
                    lambda: setattr(self, "overlay", None))

    # ================================================================ trình soạn map
    def ed_cell(self, pos):
        x, y = (pos[0] - self.EX) // self.ET, (pos[1] - self.EY) // self.ET
        return (x, y) if 0 <= x < self.EN and 0 <= y < self.EN else None

    def ed_apply(self, cell, tool):
        w, t, b = self.ed_walls, self.ed_targets, self.ed_boxes
        if tool == "erase":
            w.discard(cell), t.discard(cell), b.discard(cell)
            if self.ed_player == cell:
                self.ed_player = None
        elif tool == "wall":
            t.discard(cell), b.discard(cell)
            w.add(cell)
            if self.ed_player == cell:
                self.ed_player = None
        elif cell not in w:
            if tool == "target":
                t.add(cell)
            elif tool == "box":
                b.add(cell)
            elif tool == "player":
                self.ed_player = cell
        self.ed_solution = None

    def ed_xsb(self):
        items = set(self.ed_walls) | self.ed_targets | self.ed_boxes
        if self.ed_player:
            items.add(self.ed_player)
        if not items:
            raise ValueError("Bản đồ đang trống")
        xs, ys = [c[0] for c in items], [c[1] for c in items]
        rows = []
        for y in range(min(ys), max(ys) + 1):
            row = ""
            for x in range(min(xs), max(xs) + 1):
                c = (x, y)
                if c in self.ed_walls:
                    row += "#"
                elif c == self.ed_player:
                    row += "+" if c in self.ed_targets else "@"
                elif c in self.ed_boxes:
                    row += "*" if c in self.ed_targets else "$"
                elif c in self.ed_targets:
                    row += "."
                else:
                    row += " "
            rows.append(row.rstrip())
        return "\n".join(rows)

    def ed_level(self):
        return parse_xsb(self.ed_xsb(), name=self.texts["ename"].strip() or "map", key="editor")

    def ed_check(self):
        try:
            lv = self.ed_level()
        except ValueError as e:
            self.ed_msg = "Lỗi: " + str(e)
            return
        self.ed_msg = "Đang kiểm tra (tối đa ~12 giây)..."
        job = {"done": False, "msg": "", "sol": None}
        self.ed_job = job

        def work():
            for algo in ("IDA*", "Greedy", "A* nhanh"):
                r = run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), max_nodes=10 ** 6, time_limit=4.0)
                if r.solved:
                    job["sol"], job["msg"] = r.path, f"Giải được! ({r.algo}: {len(r.path)} bước)"
                    break
            else:
                job["msg"] = "Chưa tìm được lời giải (có thể không giải được hoặc quá khó)."
            job["done"] = True
        threading.Thread(target=work, daemon=True).start()

    def update_editor(self):
        if self.ed_job and self.ed_job["done"]:
            self.ed_msg, self.ed_solution, self.ed_job = self.ed_job["msg"], self.ed_job["sol"], None
        if self.overlay is None and not self.active:
            pressed = pygame.mouse.get_pressed()
            if pressed[0] or pressed[2]:
                cell = self.ed_cell(pygame.mouse.get_pos())
                if cell:
                    self.ed_apply(cell, self.ed_tool if pressed[0] else "erase")

    def ed_play(self):
        try:
            lv = self.ed_level()
        except ValueError as e:
            self.ed_msg = "Lỗi: " + str(e)
            return
        if self.ed_solution:
            lv.solution, lv.par = list(self.ed_solution), len(self.ed_solution)
        self.turn, self.duo_results = 1, []
        self.begin({"kind": "editor", "level": lv})

    def ed_save(self):
        try:
            self.ed_level()
            fn = save_custom(self.texts["ename"], self.ed_xsb() + "\n")
            self.ed_msg = f"Đã lưu {fn}"
        except (ValueError, OSError) as e:
            self.ed_msg = "Lỗi: " + str(e)

    def ed_load(self, delta):
        files = list_custom()
        if not files:
            self.ed_msg = "Chưa có map nào trong thư mục map."
            return
        self.ed_idx = (self.ed_idx + delta) % len(files)
        try:
            lv = load_custom(files[self.ed_idx])
        except (ValueError, OSError) as e:
            self.ed_msg = "Lỗi: " + str(e)
            return
        n = len(lv.grid)
        if n > self.EN:
            self.ed_msg = f"Map '{files[self.ed_idx]}' quá lớn cho trình soạn ({n}>{self.EN})."
            return
        self.ed_clear()
        for y in range(n):
            for x in range(n):
                if lv.grid[y][x] == WALL:
                    self.ed_walls.add((x, y))
        self.ed_targets, self.ed_boxes, self.ed_player = set(lv.targets), set(lv.boxes), lv.player
        self.texts["ename"] = os.path.splitext(files[self.ed_idx])[0][:LIMITS["ename"]]
        self.ed_msg = f"Đã nạp {files[self.ed_idx]}"

    def ed_clear(self):
        self.ed_walls, self.ed_targets, self.ed_boxes, self.ed_player = set(), set(), set(), None
        self.ed_solution = None

    def draw_editor(self):
        s, T, EX, EY, EN = self.screen, self.ET, self.EX, self.EY, self.EN
        self.text("Soạn map", self.f_l, YELLOW, (EX, 12))
        pygame.draw.rect(s, (26, 32, 44), (EX, EY, EN * T, EN * T))
        for y in range(EN):
            for x in range(EN):
                r = pygame.Rect(EX + x * T, EY + y * T, T, T)
                c = (x, y)
                if c in self.ed_walls:
                    pygame.draw.rect(s, WALL_O, r)
                    pygame.draw.rect(s, WALL_I, r.inflate(-4, -4))
                else:
                    pygame.draw.rect(s, (40, 47, 60), r, 1)
                if c in self.ed_targets:
                    pygame.draw.rect(s, RED, r.inflate(-16, -16), 2)
                    pygame.draw.circle(s, RED, r.center, 4)
                if c in self.ed_boxes:
                    rr = r.inflate(-6, -6)
                    ok = c in self.ed_targets
                    pygame.draw.rect(s, BOX_OK if ok else BOX, rr)
                    pygame.draw.rect(s, BOX_OK_L if ok else BOX_L, rr, 2)
                    pygame.draw.line(s, BOX_L, rr.topleft, rr.bottomright, 2)
                    pygame.draw.line(s, BOX_L, rr.topright, rr.bottomleft, 2)
                if c == self.ed_player:
                    pygame.draw.circle(s, BLUE, r.center, T // 2 - 6)
                    for ex in (-5, 5):
                        pygame.draw.circle(s, (255, 255, 255), (r.centerx + ex, r.centery - 4), 3)
        pygame.draw.rect(s, WALL_O, (EX - 2, EY - 2, EN * T + 4, EN * T + 4), 2)

        px = EX + EN * T + 30
        pw = W - px - 14
        self.text("Công cụ (chuột trái vẽ, phải xóa):", self.f_s, MUTED, (px, EY - 2))
        tools = [("wall", "Tường"), ("target", "Đích"), ("box", "Thùng"), ("player", "Người"), ("erase", "Xóa")]
        bw = (pw - 8) // 3
        for i, (k, lab) in enumerate(tools):
            self.button((px + (i % 3) * (bw + 4), EY + 24 + (i // 3) * 42, bw, 38), lab,
                        BTN_YELLOW if self.ed_tool == k else BTN_DARK,
                        (lambda k=k: setattr(self, "ed_tool", k)), True, self.f_s)
        self.text("Tên map:", self.f_s, MUTED, (px, EY + 118))
        self.input_box((px, EY + 140, pw, 36), "ename", "tên file...")
        rows = [("Kiểm tra giải được", BTN_BLUE, self.ed_check), ("Chơi thử", BTN_GREEN, self.ed_play),
                ("Lưu vào thư mục map", BTN_PURPLE, self.ed_save)]
        y = EY + 190
        for lab, col, act in rows:
            self.button((px, y, pw, 38), lab, col, act, True, self.f_s)
            y += 44
        third = (pw - 8) // 3
        self.button((px, y, third, 38), "‹ Tải", BTN_DARK, lambda: self.ed_load(-1), True, self.f_s)
        self.button((px + third + 4, y, third, 38), "Tải ›", BTN_DARK, lambda: self.ed_load(1), True, self.f_s)
        self.button((px + 2 * (third + 4), y, third, 38), "Xóa hết", BTN_RED, self.ed_clear, True, self.f_s)
        y += 44
        self.button((px, y, pw, 38), "Về menu (Esc)", BTN_DARK, lambda: setattr(self, "scene", "menu"),
                    True, self.f_s)
        y += 50
        for ln in self.wrap(self.ed_msg, self.f_xs, pw)[:4]:
            self.text(ln, self.f_xs, GREEN if ("Giải được" in ln or "Đã" in ln) else RED if "Lỗi" in ln else TXT,
                      (px, y))
            y += 16
        self.text("Thư mục map: " + maps_dir(), self.f_xs, MUTED, (EX, H - 34))
        self.text("Cần đúng 1 người, và số thùng bằng số đích.", self.f_xs, MUTED, (EX, H - 18))

    # ================================================================= chạy
    def draw(self):
        self.screen.fill(BG)
        self.buttons, self.inputs = [], []
        if self.scene == "menu":
            self.draw_menu()
        elif self.scene == "editor":
            self.draw_editor()
        else:
            self.draw_game()
        if self.overlay:
            self.draw_overlay()
        pygame.display.flip()

    def run(self):
        self.audio.start_music()
        running = True
        while running:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    self.on_key(e)
                elif e.type == pygame.TEXTEDITING:
                    if self.active:
                        self.ime_text = e.text
                elif e.type == pygame.TEXTINPUT:
                    if self.active:
                        self.ime_text = ""
                        self.texts[self.active] = (self.texts[self.active] + e.text)[:LIMITS[self.active]]
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.on_click(e.pos)
            self.update()
            self.draw()
            self.clock.tick(60)
        pygame.quit()


if __name__ == "__main__":
    App().run()
