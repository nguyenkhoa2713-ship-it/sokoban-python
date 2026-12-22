import math
import pygame
from ui.config import (BG, BTN_DARK, BTN_GRAY, BTN_YELLOW, H, LIMITS, MUTED, PANEL, STAR_OFF,
    STAR_ON, TXT, W, YELLOW)


class WidgetsMixin:
    """Thành phần vẽ dùng chung: chữ, nút, ô nhập, sao."""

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
