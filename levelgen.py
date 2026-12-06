"""Sinh màn chơi bằng thuật toán "kéo ngược" (reverse pull) -> luôn giải được."""
import random

from game import (DIRS, EMPTY, GRID_SIZE, NUM_BOXES, TARGET, WALL, Level)
from search import trim_loops, walk_path

G = GRID_SIZE


def build_level(level, attempt, num_boxes=NUM_BOXES, extra_pairs=0, seed_key=None):
    """Một lần thử sinh level. Trả về Level hoặc None nếu thất bại."""
    base = level if seed_key is None else seed_key
    salt = 0 if num_boxes == NUM_BOXES else num_boxes * 7919
    rng = random.Random(base * 9999 + attempt + salt)
    grid = [[EMPTY] * G for _ in range(G)]
    for i in range(G):
        grid[0][i] = grid[G - 1][i] = grid[i][0] = grid[i][G - 1] = WALL

    eff = max(1, level - 3) if attempt > 50 else level
    pairs = 2 + eff // 3 + extra_pairs

    def put_wall(x, y):
        if 1 < x < G - 2 and 1 < y < G - 2 and not (6 <= x <= 13 and 6 <= y <= 13):
            grid[y][x] = WALL

    for _ in range(pairs):
        wx = int(rng.random() * (G // 2 - 2)) + 2
        wy = int(rng.random() * (G // 2 - 2)) + 2
        put_wall(wx, wy)
        put_wall(G - 1 - wx, wy)
        put_wall(wx, G - 1 - wy)
        put_wall(G - 1 - wx, G - 1 - wy)

    empty = [(x, y) for x in range(2, G - 2) for y in range(2, G - 2) if grid[y][x] == EMPTY]
    rng.shuffle(empty)
    targets = empty[:num_boxes]
    for x, y in targets:
        grid[y][x] = TARGET
    boxes = list(targets)
    pos = {b: i for i, b in enumerate(boxes)}

    player = next(((x, y) for x in range(2, G - 2) for y in range(2, G - 2)
                   if grid[y][x] == EMPTY), None)
    if player is None:
        return None

    history = []          # (idx, pushDx, pushDy, standX, standY)
    pulls, step = 0, 0
    target_pulls = 100 + level * 15
    while step < 40000 and pulls < target_pulls:
        step += 1
        dirs = list(DIRS)
        rng.shuffle(dirs)
        px, py = player
        for dx, dy in dirs:
            tx, ty = px - dx, py - dy
            bc = (px + dx, py + dy)
            if 0 < tx < G - 1 and 0 < ty < G - 1:
                idx = pos.get(bc)
                if idx is not None and grid[ty][tx] != WALL and (tx, ty) not in pos:
                    history.append((idx, dx, dy, tx, ty))
                    del pos[bc]
                    boxes[idx] = (px, py)
                    pos[(px, py)] = idx
                    player = (tx, ty)
                    pulls += 1
                    break
        if rng.random() > 0.8:
            dx, dy = dirs[0]
            nx, ny = player[0] + dx, player[1] + dy
            if grid[ny][nx] != WALL and (nx, ny) not in pos:
                player = (nx, ny)
    if pulls < 5:
        return None

    # Dựng lời giải: đảo ngược các lần kéo thành các lần đẩy
    solution = []
    sim_p = player
    sim_b = list(boxes)
    for idx, dx, dy, sx, sy in reversed(history):
        walk = walk_path(grid, sim_p, (sx, sy), set(sim_b))
        if walk is None:
            return None
        solution.extend(walk)
        solution.append((dx, dy))
        sim_p = (sx + dx, sy + dy)
        bx, by = sim_b[idx]
        sim_b[idx] = (bx + dx, by + dy)

    solution = trim_loops(grid, targets, player, set(boxes), solution)   # bỏ vòng đẩy thừa của bộ sinh
    return Level(grid=grid, targets=targets, boxes=list(boxes), player=player,
                 solution=solution)


# Độ khó: (số thùng, số cặp tường thêm)
DIFFICULTY = {"Dễ": (10, 0), "Trung bình": (NUM_BOXES, 0), "Khó": (28, 2)}


def generate_level(level, num_boxes=NUM_BOXES, extra_pairs=0, seed_key=None):
    """Sinh level (tối đa 1000 lần thử, giống bản web). Kết quả cố định theo tham số."""
    for attempt in range(1000):
        lv = build_level(level, attempt, num_boxes, extra_pairs, seed_key)
        if lv:
            return lv
    return build_level(1, 9999) or build_level(1, 0)
