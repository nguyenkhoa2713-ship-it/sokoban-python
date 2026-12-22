import os
import pygame
import threading
import time
from game import (Game)
from levels import (CLASSIC, list_custom)
from ui.config import (DIFFS, MAX_GEN_LEVEL, MODES)
from ui.helpers import (make_level)


class FlowMixin:
    """Vòng đời ván chơi: bắt đầu, chuyển màn, thắng, đấu đôi."""

    # =================================================================== tiện ích
    def now(self):
        return pygame.time.get_ticks()

    def elapsed(self):
        end = self.t_end if self.t_end is not None else self.now()
        return (end - self.t_start) / 1000.0

    def player_name(self):
        n = self.texts["name1" if self.turn == 1 else "name2"].strip()
        return n or "Vô danh"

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

    # ================================================================= sự kiện
    def human_move(self, dx, dy):
        g = self.game
        if g and not g.won and self.overlay is None and self.scene == "game":
            self.stop_ai()
            self.hint = None
            self.ai_msg = ""
            g.move(dx, dy)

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

    def start_turn_two(self):
        self.turn = 2
        self.game.reset()
        self.seen_serial, self.anim = self.game.serial, None
        self.restart_clock()
        self.overlay = None

    def duo_again(self):
        self.turn, self.duo_results = 1, []
        self.reset_level()
