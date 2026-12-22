import random
import threading
from search import (next_push, run)
from ui.config import (AI_CHOICES, AI_TIME, HINT_MS, MODES)


class AIMixin:
    """AI giải và gợi ý (chạy ở luồng riêng)."""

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
