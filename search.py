"""Lõi tìm kiếm Sokoban: 9 thuật toán + ô chết, freeze-deadlock, heuristic Hungarian.

Trạng thái = (vị trí người, tập thùng); mỗi hành động = đẩy một thùng một ô (kèm đoạn đi bộ).
Trạng thái được chuẩn hóa theo vùng người tới được. Bên trong dùng chỉ số ô (y*n+x) để nhanh.
"""
import heapq
import math
import random
import time
from collections import Counter, deque
from dataclasses import dataclass, field

from game import DIRS, WALL

INF = 10 ** 6


# ------------------------------------------------- đi bộ (API dạng (x, y), dùng ở levelgen/test)
def flood(grid, start, boxes):
    """BFS từ start tránh tường/thùng. Trả về dict ô -> (ô trước, hướng)."""
    parents, q = {start: None}, deque([start])
    while q:
        x, y = c = q.popleft()
        for d in DIRS:
            nc = (x + d[0], y + d[1])
            if nc not in parents and grid[nc[1]][nc[0]] != WALL and nc not in boxes:
                parents[nc] = (c, d)
                q.append(nc)
    return parents


def path_from(parents, goal):
    if goal not in parents:
        return None
    out = []
    while parents[goal] is not None:
        goal, d = parents[goal]
        out.append(d)
    return out[::-1]


def walk_path(grid, start, goal, boxes):
    return [] if start == goal else path_from(flood(grid, start, boxes), goal)


def hungarian(a):
    """Chi phí ghép cặp nhỏ nhất của ma trận vuông a, O(n^3)."""
    n, big = len(a), 10 ** 9
    u, v, p, way = [0] * (n + 1), [0] * (n + 1), [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        minv, used = [big] * (n + 1), [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], big, 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0], j0 = p[j1], j1
    return -v[0]


# ------------------------------------------------------------------------------ bài toán
class Problem:
    def __init__(self, grid, targets, player, boxes, heuristic="auto"):
        n = self.n = len(grid)
        ix = lambda c: c[1] * n + c[0]
        self.xy = lambda i: (i % n, i // n)
        self.wall = [grid[i // n][i % n] == WALL for i in range(n * n)]
        # mv[i][k]: ô kề theo hướng k, hoặc -1 nếu là tường/ngoài bản đồ
        self.mv = [[-1] * 4 for _ in range(n * n)]
        for i in range(n * n):
            x, y = i % n, i // n
            for k, (dx, dy) in enumerate(DIRS):
                if 0 <= x + dx < n and 0 <= y + dy < n and not self.wall[i + dy * n + dx]:
                    self.mv[i][k] = i + dy * n + dx
        self.nbr = [[j for j in m if j >= 0] for m in self.mv]
        self.tlist = sorted(ix(t) for t in targets)
        self.targets = frozenset(self.tlist)
        self.player, self.boxes = ix(player), frozenset(ix(b) for b in boxes)
        self.pdist = {t: self._push_dist(t) for t in self.tlist}
        self.minpd = {}
        for pd in self.pdist.values():
            for c, dv in pd.items():
                if dv < self.minpd.get(c, INF):
                    self.minpd[c] = dv
        self.dead = {i for i in range(n * n) if not self.wall[i] and i not in self.minpd}
        self.hname = ("matching" if len(self.boxes) <= 10 else "push") if heuristic == "auto" else heuristic
        self._hc = {}

    def _push_dist(self, t):
        """Số lần đẩy tối thiểu đưa một thùng từ mỗi ô tới đích t (bỏ qua thùng khác)."""
        dist, q, mv = {t: 0}, deque([t]), self.mv
        while q:
            b = q.popleft()
            for k in range(4):
                a = mv[b][k ^ 1]                       # ô thùng đứng trước khi đẩy theo hướng k
                if a >= 0 and a not in dist and mv[a][k ^ 1] >= 0:
                    dist[a] = dist[b] + 1
                    q.append(a)
        return dist

    def reach(self, p, boxes):
        """Các ô người tới được -> số bước đi bộ."""
        seen, frontier, d, nbr = {p: 0}, [p], 0, self.nbr
        while frontier:
            d += 1
            nxt = []
            for c in frontier:
                for j in nbr[c]:
                    if j not in seen and j not in boxes:
                        seen[j] = d
                        nxt.append(j)
            frontier = nxt
        return seen

    def h(self, boxes):
        v = self._hc.get(boxes)
        if v is None:
            if self.hname == "manhattan":
                n, tl = self.n, self.tlist
                v = sum(min(abs(b % n - t % n) + abs(b // n - t // n) for t in tl) for b in boxes)
                if not self.dead.isdisjoint(boxes):
                    v = INF
            elif self.hname == "push" or not self.dead.isdisjoint(boxes):
                v = sum(self.minpd.get(b, INF) for b in boxes) if self.hname == "push" else INF
            else:
                v = hungarian([[self.pdist[t].get(b, INF) for t in self.tlist] for b in boxes])
            v = self._hc[boxes] = min(v, INF)
        return v

    def is_goal(self, boxes):
        return boxes <= self.targets

    # ---- deadlock ----
    def _blocked(self, a, b, boxes, seen):
        if a < 0 or b < 0 or (a in self.dead and b in self.dead):
            return True
        return any(c in boxes and self._frozen(c, boxes, seen) for c in (a, b))

    def _frozen(self, pos, boxes, seen):
        if pos in seen:
            return True
        seen.add(pos)
        m = self.mv[pos]
        r = self._blocked(m[2], m[3], boxes, seen) and self._blocked(m[0], m[1], boxes, seen)
        if not r:
            seen.discard(pos)
        return r

    def freeze_deadlock(self, to, boxes):
        """Thùng vừa đẩy tới `to` (hoặc thùng kề nó) bị kẹt vĩnh viễn ngoài ô đích?"""
        for b in [to] + [c for c in self.mv[to] if c in boxes]:
            if b not in self.targets and self._frozen(b, boxes, set()):
                return True
        return False

    def successors(self, boxes, seen):
        """Sinh (ô_đứng, hướng, ô_thùng_mới, tập_thùng_mới, bước_đi_bộ) cho mỗi cú đẩy hợp lệ."""
        for b in boxes:
            for k in range(4):
                stand = self.mv[b][k ^ 1]
                to = self.mv[b][k]
                if stand in seen and to >= 0 and to not in boxes and to not in self.dead:
                    nb = (boxes - {b}) | {to}
                    if not self.freeze_deadlock(to, nb):
                        yield stand, k, b, nb, seen[stand]

    def rebuild(self, chain):
        """chain: [(ô_đứng, hướng), ...] từ trạng thái đầu -> danh sách bước (dx, dy) gồm cả đoạn đi bộ."""
        p, boxes, out = self.player, self.boxes, []
        for stand, k in chain:
            if p != stand:
                parents, walk, c = flood_idx(self, p, boxes), [], stand
                while c != p:
                    c, d = parents[c]
                    walk.append(DIRS[d])
                out += walk[::-1]
            out.append(DIRS[k])
            b = self.mv[stand][k]
            boxes, p = (boxes - {b}) | {self.mv[b][k]}, b
        return out


def flood_idx(prob, start, boxes):
    parents, q = {start: None}, deque([start])
    while q:
        c = q.popleft()
        for k, j in enumerate(prob.mv[c]):
            if j >= 0 and j not in parents and j not in boxes:
                parents[j] = (c, k)
                q.append(j)
    return parents


# ------------------------------------------------------------------------------ kết quả
@dataclass
class SearchResult:
    algo: str
    path: list = None
    expanded: int = 0
    generated: int = 0
    seconds: float = 0.0
    status: str = "ok"     # ok | notfound | timeout | limit | cancelled
    heat: Counter = field(default_factory=Counter)

    @property
    def solved(self):
        return self.path is not None

    def summary(self):
        if self.solved:
            return f"{self.algo}: {len(self.path)} bước, {self.expanded} nút mở, {self.seconds:.2f}s"
        why = {"timeout": "hết thời gian", "limit": "vượt giới hạn nút", "cancelled": "đã dừng",
               "notfound": "không có lời giải"}.get(self.status, self.status)
        return f"{self.algo}: thất bại ({why}) sau {self.expanded} nút, {self.seconds:.2f}s"


class _Stop(Exception):
    pass


class Ctx:
    """Giữ bài toán + kết quả + ngân sách (số nút, thời gian, hủy)."""

    def __init__(self, prob, res, max_nodes, time_limit, cancel):
        self.prob, self.res, self.max_nodes = prob, res, max_nodes
        self.deadline, self.cancel, self.reason = time.time() + time_limit, cancel, None

    def tick(self):
        """Gọi mỗi lần mở một nút."""
        r = self.res
        if r.expanded >= self.max_nodes:
            self.reason = "limit"
        elif not r.expanded & 15:                    # kiểm tra đồng hồ/hủy mỗi 16 nút
            if self.cancel and self.cancel():
                self.reason = "cancelled"
            elif time.time() > self.deadline:
                self.reason = "timeout"
        if self.reason:
            raise _Stop()

    def visit(self, boxes):
        self.res.expanded += 1
        for b in boxes:
            self.res.heat[b] += 1

    def succ(self, boxes, seen):
        """Danh sách successor có h hữu hạn: (h, ô_đứng, hướng, nb, bước_đi_bộ)."""
        prob, out = self.prob, []
        inc = prob.hname == "push"                    # h(push) tính tăng dần: h cha - h(b) + h(to)
        h0, minpd = (prob.h(boxes), prob.minpd) if inc else (0, None)
        for stand, k, b, nb, w in prob.successors(boxes, seen):
            nh = h0 - minpd[b] + minpd[prob.mv[b][k]] if inc else prob.h(nb)
            if nh < INF:
                out.append((nh, stand, k, nb, w))
        self.res.generated += len(out)
        return out


# ------------------------------------------------------------------------------ thuật toán
def best_first(ctx, fkey, exact=False):
    """UCS / A* / Greedy dùng chung khung; khác nhau ở hàm ưu tiên fkey(g, h).

    exact=True: khóa trạng thái gồm cả vị trí người (không gộp theo vùng) -> số bước tối ưu thật sự,
    vì chi phí tới một vùng phụ thuộc người đứng ở đâu trong vùng."""
    prob, res = ctx.prob, ctx.res
    h0 = prob.h(prob.boxes)
    if h0 >= INF:
        return "notfound"
    nodes, counter, closed = [(None, None, None)], 0, set()
    heap = [(fkey(0, h0), 0, 0, prob.player, prob.boxes, 0)]
    while heap:
        ctx.tick()
        _, _, g, p, boxes, nid = heapq.heappop(heap)
        seen = prob.reach(p, boxes)
        key = (boxes, p if exact else min(seen))
        if key in closed:
            continue
        closed.add(key)
        if prob.is_goal(boxes):
            res.path = prob.rebuild(_pop_chain(nodes, nid))
            return
        ctx.visit(boxes)
        for nh, stand, k, nb, w in ctx.succ(boxes, seen):
            ng = g + w + 1
            nodes.append((nid, stand, k))
            counter += 1
            heapq.heappush(heap, (fkey(ng, nh), counter, ng, prob.mv[stand][k], nb, len(nodes) - 1))
    return "notfound"


def _pop_chain(nodes, nid):
    out = []
    while nid:
        par, stand, k = nodes[nid]
        out.append((stand, k))
        nid = par
    return out[::-1]


def uninformed(ctx, lifo):
    """BFS (hàng đợi) hoặc DFS có giới hạn sâu, thử nước có h nhỏ nhất trước (lifo=True)."""
    prob, res = ctx.prob, ctx.res
    nodes, best = [(None, None, None)], {}
    frontier = deque([(prob.player, prob.boxes, 0, 0)])
    while frontier:
        ctx.tick()
        p, boxes, nid, depth = frontier.pop() if lifo else frontier.popleft()
        seen = prob.reach(p, boxes)
        key = (boxes, min(seen))
        if best.get(key, INF) <= depth:
            continue
        best[key] = depth
        if prob.is_goal(boxes):
            res.path = prob.rebuild(_pop_chain(nodes, nid))
            return
        ctx.visit(boxes)
        if lifo and depth >= 120:
            continue
        succ = ctx.succ(boxes, seen)
        if lifo:
            succ.sort(key=lambda s: -s[0])
        for nh, stand, k, nb, w in succ:
            nodes.append((nid, stand, k))
            frontier.append((prob.mv[stand][k], nb, len(nodes) - 1, depth + 1))
    return "notfound"


def ida_star(ctx):
    """IDA* theo số lần đẩy (g = số push) nên các ngưỡng là số nguyên, ít vòng lặp."""
    prob, res = ctx.prob, ctx.res
    h0 = prob.h(prob.boxes)
    if h0 >= INF:
        return "notfound"
    chain, found = [], object()

    def rec(p, boxes, g, thr, tt):
        f = g + prob.h(boxes)
        if f > thr:
            return f
        if prob.is_goal(boxes):
            return found
        ctx.tick()
        seen = prob.reach(p, boxes)
        key = (boxes, min(seen))
        if tt.get(key, INF) <= g:
            return INF
        tt[key] = g
        ctx.visit(boxes)
        m = INF
        for nh, stand, k, nb, w in sorted(ctx.succ(boxes, seen), key=lambda s: s[0]):
            chain.append((stand, k))
            r = rec(prob.mv[stand][k], nb, g + 1, thr, tt)
            if r is found:
                return found
            chain.pop()
            m = min(m, r)
        return m

    thr = h0
    while thr < INF:
        r = rec(prob.player, prob.boxes, 0, thr, {})
        if r is found:
            res.path = prob.rebuild(chain)
            return
        if r >= INF:
            break
        thr = r
    return "notfound"


def hill_climb(ctx, restarts=60, sideways=40, max_steps=400, seed=0):
    """Hill Climbing (leo dốc theo h) + đi ngang có giới hạn + khởi động lại ngẫu nhiên."""
    prob, res, rng = ctx.prob, ctx.res, random.Random(seed)
    for r in range(restarts):
        p, boxes, chain = prob.player, prob.boxes, []
        for _ in range(rng.randint(1, 6) if r else 0):      # khởi động lại: vài nước ngẫu nhiên
            succ = ctx.succ(boxes, prob.reach(p, boxes))
            if not succ:
                break
            _, stand, k, boxes, _ = rng.choice(succ)
            chain.append((stand, k))
            p = prob.mv[stand][k]
        cur, side, visited = prob.h(boxes), 0, {(boxes, p)}
        for _ in range(max_steps):
            ctx.tick()
            if prob.is_goal(boxes):
                res.path = prob.rebuild(chain)
                return
            ctx.visit(boxes)
            cand = [(s[0], rng.random()) + s[1:] for s in ctx.succ(boxes, prob.reach(p, boxes))
                    if (s[3], prob.mv[s[1]][s[2]]) not in visited]
            if not cand:
                break
            nh, _, stand, k, nb, _ = min(cand, key=lambda c: c[:2])
            if nh < cur:
                side = 0
            elif nh == cur and side < sideways:
                side += 1
            else:
                break                                        # kẹt cực trị địa phương
            chain.append((stand, k))
            p, boxes, cur = prob.mv[stand][k], nb, nh
            visited.add((boxes, p))
    return "notfound"


def anneal(ctx, iters=60000, t0=1.5, seed=0):
    """Simulated Annealing: nhận nước đi xấu với xác suất exp(-Δh/T)."""
    prob, res, rng = ctx.prob, ctx.res, random.Random(seed)
    p, boxes, chain, cur = prob.player, prob.boxes, [], prob.h(prob.boxes)
    best = cur
    stall = 0
    for i in range(iters):
        ctx.tick()
        if prob.is_goal(boxes):
            res.path = prob.rebuild(chain)
            return
        res.expanded += 1
        succ = ctx.succ(boxes, prob.reach(p, boxes))
        if not succ:
            p, boxes, chain, cur = prob.player, prob.boxes, [], prob.h(prob.boxes)
            continue
        nh, stand, k, nb, _ = rng.choice(succ)
        delta = nh - cur
        if delta <= 0 or rng.random() < math.exp(-delta / max(0.05, t0 * (1 - i / iters))):
            chain.append((stand, k))
            p, boxes, cur = prob.mv[stand][k], nb, nh
        if cur < best:
            best, stall = cur, 0
            for b in boxes:
                res.heat[b] += 1
        else:
            stall += 1
            if stall > 1500:                                 # tái khởi động khi kẹt lâu
                p, boxes, chain, cur = prob.player, prob.boxes, [], prob.h(prob.boxes)
                best, stall = cur, 0
    return "notfound"


# ------------------------------------------------------------------------------ điều phối
ALGOS = ["A*", "A* nhanh", "BFS", "DFS", "UCS", "Greedy", "IDA*", "Hill Climbing", "Annealing",
         "Q-learning"]
_RUN = {
    "A*": lambda c: best_first(c, lambda g, h: g + h, exact=True),
    # A* trọng số: w=3 cho map ít thùng; nhiều thùng cần w=8 (đo: giải 8/20 ca so với 3/20 khi w=3)
    "A* nhanh": lambda c: best_first(c, lambda g, h, w=3 if len(c.prob.boxes) <= 8 else 8: g + w * h),
    "UCS": lambda c: best_first(c, lambda g, h: g, exact=True),
    "Greedy": lambda c: best_first(c, lambda g, h: h),
    "BFS": lambda c: uninformed(c, False),
    "DFS": lambda c: uninformed(c, True),
    "IDA*": ida_star, "Hill Climbing": hill_climb, "Annealing": anneal,
}


def run(name, grid, targets, player, boxes, max_nodes=300000, time_limit=15.0,
        cancel=None, heuristic="auto"):
    """Chạy thuật toán `name`; luôn trả về SearchResult (kể cả khi thất bại)."""
    t0 = time.time()
    if name == "Q-learning":
        from rl import run_qlearning
        return run_qlearning(grid, targets, player, set(boxes), min(time_limit, 30.0), cancel)
    if name not in _RUN:
        raise ValueError(f"Thuật toán không có: {name}")
    res = SearchResult(name)
    if len(boxes) != len(targets):
        res.status = "notfound"
        return res
    prob = Problem(grid, targets, player, boxes, heuristic)
    ctx = Ctx(prob, res, max_nodes, time_limit, cancel)
    try:
        res.status = _RUN[name](ctx) or "ok"
    except _Stop:
        res.status, res.path = ctx.reason, None
    res.heat = Counter({prob.xy(i): v for i, v in res.heat.items()})
    res.seconds = time.time() - t0
    return res


def best_solution(grid, targets, player, boxes, budget=4.0):
    """Lời giải tham chiếu ngắn nhất tìm được (danh sách (dx, dy)) hoặc None.

    A* nhanh cho lời giải sớm, rồi A* chính xác (tối ưu số bước) nếu kịp; dự phòng IDA*/Greedy."""
    best = None
    for algo, limit in (("A* nhanh", budget / 2), ("A*", min(1.5, budget / 2))):
        r = run(algo, grid, targets, player, boxes, max_nodes=10 ** 6, time_limit=limit)
        if r.solved and (best is None or len(r.path) < len(best)):
            best = r.path
    for algo in ("IDA*", "Greedy"):
        if best is not None:
            break
        r = run(algo, grid, targets, player, boxes, max_nodes=10 ** 6, time_limit=budget)
        best = r.path
    return best


def trim_loops(grid, targets, player, boxes, moves):
    """Rút ngắn một lời giải (danh sách (dx, dy)) bằng cách cắt các vòng thừa.

    Nếu cấu hình thùng lặp lại sau cú đẩy i và j (i < j) thì đoạn giữa là thừa: bỏ các cú đẩy i..j-1.
    Sau đoạn cắt, trạng thái từ cú đẩy j trở đi giống hệt bản gốc, nên chỉ cần kiểm tra người đi bộ được
    từ chỗ đang đứng tới ô đứng của cú đẩy j. Đường đi bộ được dựng lại ngắn nhất. Không bao giờ dài hơn bản gốc."""
    prob = Problem(grid, targets, player, boxes)
    p, bx, chain = prob.player, prob.boxes, []
    for d in moves:
        q = prob.mv[p][DIRS.index(tuple(d))]
        if q < 0:
            return list(moves)
        if q in bx:                                  # cú đẩy: ghi (ô đứng, hướng)
            k = DIRS.index(tuple(d))
            chain.append((p, k))
            bx = (bx - {q}) | {prob.mv[q][k]}
        p = q
    while True:
        states, players, bx, p = [], [], prob.boxes, prob.player
        for stand, k in chain:
            states.append(bx)
            players.append(p)
            b = prob.mv[stand][k]
            bx, p = (bx - {b}) | {prob.mv[b][k]}, b
        states.append(bx)                            # trạng thái cuối (mọi thùng đã vào đích)
        where = {}
        for i, s in enumerate(states):
            where.setdefault(s, []).append(i)
        cut = None
        for i in range(len(chain)):
            for j in reversed(where[states[i]]):
                if j <= i:
                    break
                if j == len(chain) or chain[j][0] in prob.reach(players[i], states[i]):
                    cut = (i, j)
                    break
            if cut:
                break
        if not cut:
            break
        chain = chain[:cut[0]] + chain[cut[1]:]
    out = prob.rebuild(chain)
    return out if len(out) <= len(moves) else list(moves)


def next_push(player, boxes, path):
    """Cú đẩy kế tiếp trong một lời giải: (các ô người đi qua kể cả ô hiện tại, ô thùng bị đẩy, hướng đẩy).

    path là danh sách (dx, dy) bắt đầu từ trạng thái (player, boxes). Trả về None nếu path không có cú đẩy nào."""
    cells, p = [tuple(player)], tuple(player)
    for dx, dy in path:
        q = (p[0] + dx, p[1] + dy)
        if q in boxes:
            return cells, q, (dx, dy)
        cells.append(q)
        p = q
    return None
