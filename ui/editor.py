import os
import pygame
import threading
from game import (WALL)
from levels import (list_custom, load_custom, maps_dir, parse_xsb, save_custom)
from search import (run)
from ui.config import (BLUE, BOX, BOX_L, BOX_OK, BOX_OK_L, BTN_BLUE, BTN_DARK, BTN_GREEN,
    BTN_PURPLE, BTN_RED, BTN_YELLOW, GREEN, H, LIMITS, MUTED, RED, TXT, W, WALL_I, WALL_O,
    YELLOW)


class EditorMixin:
    """Trình soạn map."""

    EN, ET, EX, EY = 12, 40, 20, 60          # kích thước lưới/ô/vị trí của trình soạn map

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
