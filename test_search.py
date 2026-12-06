"""pytest: thuật toán tìm kiếm, map cổ điển, XSB, lưu điểm, sinh level.   pytest -q"""
import pytest

from game import WALL, Game
from levelgen import generate_level
from levels import CLASSIC, classic_level, parse_xsb, to_xsb
from search import ALGOS, hungarian, run
from storage import Store, stars_for

SMALL = [0, 1, 2, 3, 4, 5, 6]          # các map nhỏ: mọi thuật toán phải giải được


def replay(lv, path):
    g = Game(lv)
    for d in path:
        assert g.move(*d), "bước đi không hợp lệ"
    return g.won


@pytest.mark.parametrize("i", range(len(CLASSIC)))
def test_classic_parses(i):
    lv = classic_level(i)
    assert len(lv.boxes) == len(lv.targets) >= 1


@pytest.mark.parametrize("algo", [a for a in ALGOS if a != "Q-learning"])
@pytest.mark.parametrize("i", SMALL)
def test_algorithms_solve_small_maps(algo, i):
    lv = classic_level(i)
    r = run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=10)
    assert r.solved, r.summary()
    assert replay(lv, r.path)


@pytest.mark.parametrize("i", [0, 1, 2, 3])
def test_qlearning_tiny(i):
    lv = classic_level(i)
    r = run("Q-learning", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=10)
    assert r.solved and replay(lv, r.path)


def test_astar_not_longer_than_bfs_on_pushes_map():
    lv = classic_level(4)
    a = run("A*", lv.grid, lv.targets, lv.player, set(lv.boxes))
    b = run("BFS", lv.grid, lv.targets, lv.player, set(lv.boxes))
    assert len(a.path) <= len(b.path)


def test_hard_map_idastar_and_greedy():
    lv = classic_level(8)
    for algo in ("IDA*", "Greedy"):
        r = run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=20)
        assert r.solved and replay(lv, r.path)


def test_unsolvable_detected():
    lv = parse_xsb("#####\n#$@.#\n#####\n")        # thùng sát tường trái, không đẩy sang phải được
    r = run("A*", lv.grid, lv.targets, lv.player, set(lv.boxes))
    assert not r.solved and r.status == "notfound"


def test_budget_respected():
    lv = classic_level(8)
    r = run("BFS", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=0.3)
    assert not r.solved and r.status == "timeout" and r.seconds < 2


def test_hungarian():
    assert hungarian([[4, 1, 3], [2, 0, 5], [3, 2, 2]]) == 5


def test_xsb_roundtrip():
    for i in range(len(CLASSIC)):
        lv = classic_level(i)
        lv2 = parse_xsb(to_xsb(lv))
        assert len(lv2.boxes) == len(lv.boxes) and len(lv2.targets) == len(lv.targets)


@pytest.mark.parametrize("bad", ["", "#####\n#$.#\n#####", "#####\n#@$$.#\n#####", "#####\n#@@$.#\n#####"])
def test_xsb_rejects_bad(bad):
    with pytest.raises(ValueError):
        parse_xsb(bad)


@pytest.mark.parametrize("diff", [(10, 0), (21, 0), (28, 2)])
def test_generated_levels_solvable_and_reproducible(diff):
    lv = generate_level(3, *diff)
    assert len(lv.boxes) == diff[0]
    g = Game(lv)
    for d in lv.solution:
        if g.won:
            break
        assert g.move(*d)
    assert g.won
    assert generate_level(3, *diff).solution == lv.solution


def test_stars_and_store(tmp_path):
    assert stars_for(10, 10) == 3 and stars_for(15, 10) == 2 and stars_for(40, 10) == 1 and stars_for(5, 0) == 0
    st = Store(str(tmp_path / "s.json"))
    nb, stars, rank = st.record("k", "An", 30, 12.0, 28)
    assert nb and stars == 3 and rank == 1
    nb, _, rank = st.record("k", "Binh", 25, 20.0, 28)
    assert nb and rank == 1
    nb, _, rank = st.record("k", "Cuong", 18, 5.0, 28, assisted=True)   # dùng AI: không vào bảng
    assert not nb and rank is None
    st2 = Store(str(tmp_path / "s.json"))                                # đọc lại từ đĩa
    assert [e["name"] for e in st2.leaderboard("k")] == ["Binh", "An"]
    assert st2.best("k")["moves"] == 25


def test_leaderboard_capped(tmp_path):
    st = Store(str(tmp_path / "s.json"))
    for i in range(15):
        st.record("k", f"p{i}", 100 - i, 1.0, 50)
    assert len(st.leaderboard("k")) == 10


def test_midgame_many_boxes_astar_fast():
    """Map 21 thùng, còn ~80 bước: 'A* nhanh' (w=8 khi nhiều thùng) phải giải được trong 10 giây."""
    lv = generate_level(10, 21, 1)
    g = Game(lv)
    for d in lv.solution[:len(lv.solution) - 80]:
        g.move(*d)
    r = run("A* nhanh", lv.grid, lv.targets, g.player, set(g.boxes), max_nodes=10 ** 6, time_limit=10)
    assert r.solved
    for d in r.path:
        assert g.move(*d)
    assert g.won


@pytest.mark.parametrize("n", [1, 5, 9, 15, 20])
def test_pruning_never_rejects_reference_solution(n):
    """Ô chết / freeze-deadlock / h=INF không được cắt nhầm cú đẩy nào trong lời giải sinh sẵn."""
    from search import DIRS, INF, Problem
    lv = generate_level(n, 21, 1)
    w = len(lv.grid)
    prob = Problem(lv.grid, lv.targets, lv.player, set(lv.boxes))
    g = Game(lv)
    for d in lv.solution:
        before = frozenset(y * w + x for x, y in g.boxes)
        g.move(*d)
        if frozenset(y * w + x for x, y in g.boxes) != before:       # vừa đẩy một thùng
            b = g.player[1] * w + g.player[0]
            to = prob.mv[b][DIRS.index(d)]
            nb = (before - {b}) | {to}
            assert to not in prob.dead and not prob.freeze_deadlock(to, nb) and prob.h(nb) < INF


def test_astar_exact_never_longer_than_weighted():
    """A* (khóa theo cả vị trí người) tối ưu số bước: không bao giờ dài hơn A* nhanh; lời giải chơi lại hợp lệ."""
    for i in range(8):
        lv = classic_level(i)
        opt = run("A*", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=10)
        fast = run("A* nhanh", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=10)
        assert opt.solved and fast.solved and len(opt.path) <= len(fast.path)
        g = Game(lv)
        assert all(g.move(*d) for d in opt.path) and g.won


def test_best_solution_is_shortest_and_valid():
    from search import best_solution
    for i in range(9):
        lv = classic_level(i)
        path = best_solution(lv.grid, lv.targets, lv.player, set(lv.boxes), budget=4.0)
        assert path
        g = Game(lv)
        assert all(g.move(*d) for d in path) and g.won
        ida = run("IDA*", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=4)
        assert len(path) <= len(ida.path)


def _raw_generated(n, boxes=21, pairs=1):
    """Level sinh ra nhưng chưa cắt vòng (để test trim_loops)."""
    import levelgen
    orig = levelgen.trim_loops
    levelgen.trim_loops = lambda g, t, p, b, m: m
    try:
        return generate_level(n, boxes, pairs)
    finally:
        levelgen.trim_loops = orig


@pytest.mark.parametrize("n", [1, 5, 10, 15, 20])
def test_trim_loops_shorter_valid_and_idempotent(n):
    from search import trim_loops
    raw = _raw_generated(n)
    args = (raw.grid, raw.targets, raw.player, set(raw.boxes))
    once = trim_loops(*args, raw.solution)
    assert len(once) < len(raw.solution)                       # bộ sinh luôn để lại vòng thừa
    g = Game(raw)
    assert all(g.move(*d) for d in once) and g.won             # vẫn là lời giải hợp lệ
    assert len(trim_loops(*args, once)) == len(once)           # cắt thêm lần nữa không đổi


@pytest.mark.parametrize("diff", [(10, 0), (21, 0), (28, 2)])
def test_generate_level_trimmed_solution_wins(diff):
    for n in (1, 7, 13):
        lv = generate_level(n, *diff)
        g = Game(lv)
        assert all(g.move(*d) for d in lv.solution) and g.won
        raw = _raw_generated(n, *diff)
        assert (raw.grid, raw.boxes, raw.player, raw.targets) == (lv.grid, lv.boxes, lv.player, lv.targets)
        assert len(lv.solution) <= len(raw.solution)


def _check_next_push(lv, game, path):
    """next_push phải mô tả đúng: đi theo cells rồi đẩy `box` theo `d` đúng như path thực hiện."""
    from search import next_push
    info = next_push(game.player, game.boxes, path)
    assert info is not None
    cells, box, d = info
    assert cells[0] == game.player and box in game.boxes
    assert len(cells) - 1 + 1 <= len(path)
    for a, b in zip(cells, cells[1:]):                         # từng bước đi bộ hợp lệ
        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
        assert lv.grid[b[1]][b[0]] != WALL and b not in game.boxes
    assert (cells[-1][0] + d[0], cells[-1][1] + d[1]) == box   # ô đứng sát thùng, đẩy theo d
    g2 = Game(lv)
    g2.player, g2.boxes = game.player, set(game.boxes)
    for step in path[:len(cells)]:                             # thực hiện đúng walk + 1 cú đẩy
        assert g2.move(*step)
    assert (box[0] + d[0], box[1] + d[1]) in g2.boxes and box not in g2.boxes


@pytest.mark.parametrize("n", [2, 8, 12])
def test_next_push_on_generated_level(n):
    lv = generate_level(n, 21, 1)
    for cut in range(0, len(lv.solution) - 1, max(1, len(lv.solution) // 12)):
        g = Game(lv)
        for d in lv.solution[:cut]:
            g.move(*d)
        _check_next_push(lv, g, lv.solution[cut:])


def test_next_push_on_classic_levels_via_search():
    for i in range(8):
        lv = classic_level(i)
        r = run("A*", lv.grid, lv.targets, lv.player, set(lv.boxes), time_limit=10)
        _check_next_push(lv, Game(lv), r.path)


def test_next_push_none_without_push():
    from search import next_push
    assert next_push((1, 1), set(), []) is None
    assert next_push((1, 1), {(5, 5)}, [(1, 0), (0, 1)]) is None
