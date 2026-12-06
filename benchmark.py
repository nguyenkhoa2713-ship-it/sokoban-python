"""So sánh các thuật toán trên bộ map cổ điển.

    python benchmark.py                 # chạy, ghi benchmark_results/ (CSV, Markdown, biểu đồ PNG)
    python benchmark.py --time 5        # giới hạn 5 giây mỗi lần chạy
"""
import argparse
import csv
import os
from multiprocessing import Pool

from game import Game
from levels import CLASSIC, classic_level
from search import ALGOS, run


def _job(args):
    algo, idx, tl, heur = args
    lv = classic_level(idx)
    r = run(algo, lv.grid, lv.targets, lv.player, set(lv.boxes), max_nodes=10 ** 7,
            time_limit=tl, heuristic=heur)
    ok, pushes = False, 0
    if r.solved:                              # xác minh lời giải bằng cách chơi lại thật
        g = Game(lv)
        for d in r.path:
            before = set(g.boxes)
            if not g.move(*d):
                break
            pushes += before != g.boxes
        ok = g.won
    return dict(algo=algo, level=idx + 1, name=lv.name, boxes=len(lv.boxes), heuristic=heur,
                solved=int(ok), moves=len(r.path) if ok else "", pushes=pushes if ok else "",
                expanded=r.expanded, generated=r.generated, seconds=round(r.seconds, 3),
                status="ok" if ok else r.status)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=8.0)
    ap.add_argument("--out", default="benchmark_results")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    n = len(CLASSIC)

    jobs = [(a, i, args.time, "auto") for i in range(n) for a in ALGOS
            if not (a == "Q-learning" and len(classic_level(i).boxes) > 3)]
    # so sánh heuristic (A*) trên các map vừa
    jobs += [("A*", i, args.time, h) for i in range(n) for h in ("manhattan", "push", "matching")
             if len(classic_level(i).boxes) >= 3 and i != 8]
    with Pool(2) as pool:
        rows = pool.map(_job, jobs, chunksize=1)

    cols = list(rows[0].keys())
    with open(os.path.join(args.out, "results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    write_markdown(rows, args.out)
    write_charts(rows, args.out)
    print("Đã ghi vào", args.out)


def write_markdown(rows, out):
    main_rows = [r for r in rows if r["heuristic"] == "auto"]
    lines = ["# Kết quả so sánh thuật toán\n",
             "Mỗi ô: số bước | số nút mở | giây. `✗` = không giải được trong giới hạn.\n"]
    levels = sorted({r["level"] for r in main_rows})
    head = "| Thuật toán | " + " | ".join(f"L{l} ({next(r['boxes'] for r in main_rows if r['level'] == l)}📦)"
                                          for l in levels) + " |"
    lines += [head, "|" + "---|" * (len(levels) + 1)]
    for a in ALGOS:
        cells = []
        for l in levels:
            m = [r for r in main_rows if r["algo"] == a and r["level"] == l]
            if not m:
                cells.append("–")
            elif m[0]["solved"]:
                cells.append(f"{m[0]['moves']} \\| {m[0]['expanded']} \\| {m[0]['seconds']}")
            else:
                cells.append(f"✗ ({m[0]['status']})")
        lines.append(f"| {a} | " + " | ".join(cells) + " |")
    hr = [r for r in rows if r["heuristic"] != "auto"]
    if hr:
        lines += ["", "## A* với các heuristic khác nhau (số nút mở / giây)\n",
                  "| Map | manhattan | push | matching (Hungarian) |", "|---|---|---|---|"]
        for l in sorted({r["level"] for r in hr}):
            cells = []
            for h in ("manhattan", "push", "matching"):
                m = [r for r in hr if r["level"] == l and r["heuristic"] == h]
                cells.append("–" if not m else (f"{m[0]['expanded']} / {m[0]['seconds']}s"
                                                 if m[0]["solved"] else "✗"))
            lines.append(f"| L{l} | " + " | ".join(cells) + " |")
    with open(os.path.join(out, "results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def write_charts(rows, out):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Không có matplotlib - bỏ qua biểu đồ")
        return
    main_rows = [r for r in rows if r["heuristic"] == "auto"]
    levels = sorted({r["level"] for r in main_rows})
    algos = [a for a in ALGOS if any(r["algo"] == a for r in main_rows)]
    width = 0.8 / len(algos)
    fig, axes = plt.subplots(3, 1, figsize=(13, 13), sharex=True)
    specs = [("expanded", "Số nút đã mở (log)", True), ("seconds", "Thời gian (giây, log)", True),
             ("moves", "Độ dài lời giải (số bước)", False)]
    for ax, (field, title, logy) in zip(axes, specs):
        for k, a in enumerate(algos):
            xs, ys, fx = [], [], []
            for i, l in enumerate(levels):
                m = [r for r in main_rows if r["algo"] == a and r["level"] == l]
                if not m:
                    continue
                x = i + k * width
                if m[0]["solved"]:
                    xs.append(x)
                    ys.append(max(float(m[0][field]), 1e-3 if field == "seconds" else 1))
                else:
                    fx.append(x)
            ax.bar(xs, ys, width, label=a)
            top = ax.get_ylim()[1] if ys else 1
            ax.plot(fx, [top * 0.02 if not logy else 1] * len(fx), "x", color="red", markersize=5)
        if logy:
            ax.set_yscale("log")
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.3)
    axes[-1].set_xticks([i + 0.4 for i in range(len(levels))])
    axes[-1].set_xticklabels([f"L{l}" for l in levels])
    axes[0].legend(ncol=5, fontsize=8)
    fig.suptitle("So sánh thuật toán giải Sokoban (✗ đỏ = không giải được trong giới hạn)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "compare.png"), dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
