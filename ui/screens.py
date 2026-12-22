import pygame
from ui.config import (BTN_DARK, BTN_YELLOW, DIFFS, GUIDE, MODES, MUTED, PANEL, RED, SOURCES,
    STAR_OFF, STAR_ON, TXT, W, YELLOW)
from ui.helpers import (fmt_time, spec_key)


class ScreensMixin:
    """Màn hình menu, hướng dẫn, bảng xếp hạng."""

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
