"""Học tăng cường (Q-learning dạng bảng) cho các map nhỏ + xuất dataset từ solver.

    python rl.py --level 3              # huấn luyện Q-learning trên map cổ điển số 3
    python rl.py --dataset out.jsonl    # xuất (trạng thái -> nước đi tốt nhất) từ lời giải solver

Q-learning dạng bảng chỉ phù hợp map nhỏ (ít thùng): số trạng thái bùng nổ rất nhanh khi
thêm thùng. Để mở rộng cần xấp xỉ hàm (DQN) - xem README.
"""
import argparse
import json
import random
import time

from game import DIRS, TARGET, WALL
from levels import xsb_rows
from search import SearchResult

ACTIONS = DIRS   # (0,-1) lên, (0,1) xuống, (-1,0) trái, (1,0) phải


def _step(grid, p, boxes, a):
    """Trả về (p', boxes', hợp_lệ)."""
    dx, dy = ACTIONS[a]
    nx, ny = p[0] + dx, p[1] + dy
    if grid[ny][nx] == WALL:
        return p, boxes, False
    if (nx, ny) in boxes:
        bx, by = nx + dx, ny + dy
        if grid[by][bx] == WALL or (bx, by) in boxes:
            return p, boxes, False
        return (nx, ny), (boxes - {(nx, ny)}) | {(bx, by)}, True
    return (nx, ny), boxes, True


def _corner_dead(grid, c):
    x, y = c
    if grid[y][x] == TARGET:
        return False
    u, d = grid[y - 1][x] == WALL, grid[y + 1][x] == WALL
    l, r = grid[y][x - 1] == WALL, grid[y][x + 1] == WALL
    return (u and l) or (u and r) or (d and l) or (d and r)


def train(grid, targets, player, boxes, time_limit=8.0, cancel=None, seed=0,
          alpha=0.4, gamma=0.97, max_steps=None):
    """Huấn luyện Q-learning; dừng ngay khi chính sách tham lam giải được map.
    Trả về (path|None, số_episode, số_trạng_thái)."""
    rng = random.Random(seed)
    tset = frozenset(targets)
    boxes0 = frozenset(boxes)
    Q = {}
    max_steps = max_steps or 40 + 25 * len(boxes0)
    t0 = time.time()
    ep = 0

    def qvals(s):
        v = Q.get(s)
        if v is None:
            v = Q[s] = [0.0] * 4
        return v

    def greedy_path():
        p, b, path, seen = player, boxes0, [], set()
        for _ in range(max_steps * 2):
            if b <= tset:
                return path
            s = (p, b)
            if s in seen:
                return None
            seen.add(s)
            q = Q.get(s)
            if not q:
                return None
            a = max(range(4), key=lambda i: q[i])
            p, b, ok = _step(grid, p, b, a)
            if not ok:
                return None
            path.append(ACTIONS[a])
        return None

    while time.time() - t0 < time_limit:
        if cancel and cancel():
            break
        ep += 1
        eps = max(0.08, 1.0 - ep / 4000)
        p, b = player, boxes0
        for _ in range(max_steps):
            s = (p, b)
            q = qvals(s)
            a = rng.randrange(4) if rng.random() < eps else max(range(4), key=lambda i: (q[i], rng.random()))
            np_, nb, ok = _step(grid, p, b, a)
            if not ok:
                r, done = -3.0, False
            else:
                r, done = -1.0, False
                on_before = len(b & tset)
                on_after = len(nb & tset)
                r += 25.0 * (on_after - on_before)
                if nb <= tset:
                    r, done = r + 200.0, True
                elif any(_corner_dead(grid, c) for c in nb - b):
                    r, done = r - 60.0, True
            nxt = 0.0 if done else max(qvals((np_, nb)))
            q[a] += alpha * (r + gamma * nxt - q[a])
            p, b = np_, nb
            if done:
                break
        if ep % 100 == 0:
            path = greedy_path()
            if path is not None:
                return path, ep, len(Q)
    return greedy_path(), ep, len(Q)


def run_qlearning(grid, targets, player, boxes, time_limit=8.0, cancel=None):
    t0 = time.time()
    res = SearchResult("Q-learning")
    if len(boxes) > 4:
        res.status = "notfound"
        res.seconds = time.time() - t0
        return res
    path, ep, nstates = train(grid, targets, player, boxes, time_limit, cancel)
    res.path, res.expanded, res.generated = path, ep, nstates
    if path is None:
        res.status = "cancelled" if cancel and cancel() else "timeout"
    res.seconds = time.time() - t0
    return res


# ------------------------------------------------------------------- dataset
def export_dataset(path, algo="IDA*", time_limit=10.0):
    """Mỗi dòng JSONL: {level, step, state: [...], action: 0..3}, lấy từ lời giải solver."""
    from levels import CLASSIC, classic_level
    from search import run
    count = 0
    with open(path, "w", encoding="utf-8") as f:
        for i in range(len(CLASSIC)):
            lv = classic_level(i)
            res = run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=time_limit)
            if not res.solved:
                res = run("Greedy", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=time_limit)
            if not res.solved:
                continue
            p, b, tset = lv.player, frozenset(lv.boxes), frozenset(lv.targets)
            for step, d in enumerate(res.path):
                f.write(json.dumps({"level": i + 1, "step": step,
                                    "state": xsb_rows(lv.grid, p, b, tset),
                                    "action": ACTIONS.index(d)}, ensure_ascii=False) + "\n")
                count += 1
                a = ACTIONS.index(d)
                p, b, _ = _step(lv.grid, p, b, a)
    return count


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=3)
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--dataset", help="xuất dataset JSONL ra file này")
    args = ap.parse_args()
    if args.dataset:
        print("Đã ghi", export_dataset(args.dataset), "mẫu ->", args.dataset)
    else:
        from levels import classic_level
        lv = classic_level(args.level - 1)
        r = run_qlearning(lv.grid, lv.targets, lv.player, set(lv.boxes), args.seconds)
        print(lv.name, "->", f"{len(r.path)} bước" if r.path else "chưa học được",
              f"({r.expanded} episode, {r.generated} trạng thái, {r.seconds:.1f}s)")
