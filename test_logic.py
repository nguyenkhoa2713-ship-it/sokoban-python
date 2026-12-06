"""Kiểm thử logic (không cần pygame):  python test_logic.py"""
import time

from game import Game, NUM_BOXES, WALL
from levelgen import generate_level
from search import run


def check_level(n):
    t = time.time()
    lv = generate_level(n)
    dt = time.time() - t
    assert len(lv.boxes) == NUM_BOXES and len(set(lv.boxes)) == NUM_BOXES, "thùng trùng/thiếu"
    assert all(lv.grid[y][x] != WALL for x, y in lv.boxes)
    g = Game(lv)
    for dx, dy in lv.solution:
        if g.won:      # có thể thắng sớm (thùng giống nhau đổi chỗ), bước thừa bị bỏ qua
            break
        assert g.move(dx, dy), f"level {n}: lời giải có bước không hợp lệ"
    assert g.won, f"level {n}: làm theo lời giải mà chưa thắng"
    # tái lập: sinh lại phải ra cùng map
    lv2 = generate_level(n)
    assert lv2.boxes == lv.boxes and lv2.solution == lv.solution, "không tái lập được"
    return dt, len(lv.solution)


def test_undo_reset():
    lv = generate_level(1)
    g = Game(lv)
    for dx, dy in lv.solution[:30]:
        g.move(dx, dy)
    assert g.moves == 30 and not g.deviated
    for _ in range(10):
        assert g.undo()
    assert g.moves == 20 and g.plan_index == 20
    g.move(*(lv.solution[20]))          # đi tiếp đúng
    assert not g.deviated
    g.reset()
    assert g.moves == 0 and g.boxes == set(lv.boxes) and g.player == lv.player


def test_solver_midgame():
    """Cho người chơi đi theo lời giải gần hết, rồi solver phải giải nốt phần còn lại."""
    lv = generate_level(1)
    g = Game(lv)
    cut = len(lv.solution) - 25
    for dx, dy in lv.solution[:cut]:
        g.move(dx, dy)
    t = time.time()
    plan = run("A* nhanh", lv.grid, lv.targets, g.player, set(g.boxes), time_limit=20).path
    assert plan is not None, "solver không giải được đoạn cuối"
    for dx, dy in plan:
        assert g.move(dx, dy)
    assert g.won
    print(f"  solver: {len(plan)} bước trong {time.time() - t:.2f}s")


if __name__ == "__main__":
    for n in range(1, 21):
        dt, ln = check_level(n)
        print(f"level {n:2d}: OK  (sinh {dt:.2f}s, lời giải {ln} bước)")
    test_undo_reset()
    print("undo/reset: OK")
    test_solver_midgame()
    print("solver: OK")
