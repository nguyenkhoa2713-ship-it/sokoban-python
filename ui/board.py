import math
import pygame
from game import (TARGET, WALL)
from ui.config import (AI_CHOICES, BLUE, BOARD, BOX, BOX_L, BOX_OK, BOX_OK_L, BTN_BLUE,
    BTN_DARK, BTN_GREEN, BTN_PURPLE, BTN_RED, BX, BY, GREEN, H, MODES, MUTED, PANEL, PW, PX,
    RED, TILE_MAX, TXT, W, WALL_I, WALL_O, YELLOW)
from ui.helpers import (fmt_time)


class BoardMixin:
    """Vẽ bàn chơi, bảng thông tin và lớp phủ khi thắng."""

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
