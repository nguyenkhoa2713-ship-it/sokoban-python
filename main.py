"""Sokoban (Group 16) - bản Python/pygame.

Chạy:  python main.py
"""
import os

os.environ.setdefault("SDL_IME_SHOW_UI", "1")   # bộ gõ tiếng Việt hiện cửa sổ gợi ý của hệ điều hành

import pygame
from audio import (Audio)
from game import (TARGET)
from storage import (Store)
from ui.config import (AI_STEP_MS, ANIM_MS, BG, H, HINT_MS, LIMITS, SCAN_MS, W)
from ui.helpers import (load_font)
from ui.flow import (FlowMixin)
from ui.ai import (AIMixin)
from ui.widgets import (WidgetsMixin)
from ui.screens import (ScreensMixin)
from ui.board import (BoardMixin)
from ui.editor import (EditorMixin)


class App(FlowMixin, AIMixin, WidgetsMixin, ScreensMixin, BoardMixin, EditorMixin):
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


if __name__ == '__main__':
    App().run()
