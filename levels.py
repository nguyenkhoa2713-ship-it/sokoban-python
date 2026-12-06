"""Đọc/ghi map định dạng XSB và bộ map cổ điển (nhỏ, 1-10 thùng).

Ký hiệu XSB:  # tường | khoảng trắng/_/- sàn | . đích | $ thùng | * thùng trên đích
              @ người | + người trên đích
"""
import os

from game import EMPTY, TARGET, WALL, Level

CLASSIC = [
    ("Làm quen", """
#####
#@$.#
#####
"""),
    ("Rẽ góc", """
######
#@   #
# $  #
#  . #
######
"""),
    ("Hai thùng", """
#######
#.  . #
#  $$ #
#  @  #
#######
"""),
    ("Hai đích", """
#######
#     #
# .$. #
#  $  #
#  @  #
#######
"""),
    ("Ba thùng", """
########
#  .   #
#  .$  #
# $@$. #
#      #
########
"""),
    ("Hành lang", """
#########
#       #
# ##### #
# #.  . #
# # $$@ #
# #   # #
#       #
#########
"""),
    ("Ba đích dọc", """
########
#      #
# .$.  #
#  $@  #
# .$   #
#      #
########
"""),
    ("Bốn góc", """
#########
#.  #  .#
#  $ $  #
#   @   #
#  $ $  #
#.  #  .#
#########
"""),
    ("Thử thách", """
    #####
    #   #
    #$  #
  ###  $##
  #  $ $ #
### # ## #   ######
#   # ## #####  ..#
# $  $          ..#
##### ### #@##  ..#
    #     #########
    #######
"""),
    ("Kho hàng", """
########
#      #
# .**$@#
#   .. #
#  $$  #
#      #
#      #
########
"""),
]


def parse_xsb(text, name="", key=""):
    """XSB -> Level (lưới vuông, thêm viền tường để luôn khép kín)."""
    lines = [ln.rstrip("\n") for ln in text.strip("\n").split("\n")]
    lines = [ln for ln in lines if ln.strip() != ""]
    if not lines:
        raise ValueError("Map rỗng")
    w, h = max(len(ln) for ln in lines), len(lines)
    n = max(w, h) + 2
    grid = [[WALL] * n for _ in range(n)]
    targets, boxes, player = [], [], None
    for y, ln in enumerate(lines):
        # ô nằm "ngoài" bản đồ (ngoài tường) coi như tường; sàn chỉ bên trong
        for x, ch in enumerate(ln):
            gx, gy = x + 1, y + 1
            if ch == "#":
                continue
            if ch == " " and not _inside(lines, x, y):
                continue
            grid[gy][gx] = EMPTY
            if ch in ".*+":
                grid[gy][gx] = TARGET
                targets.append((gx, gy))
            if ch in "$*":
                boxes.append((gx, gy))
            if ch in "@+":
                if player is not None:
                    raise ValueError("Có hơn một người chơi")
                player = (gx, gy)
    if player is None:
        raise ValueError("Thiếu người chơi (@)")
    if not boxes:
        raise ValueError("Thiếu thùng ($)")
    if len(boxes) != len(targets):
        raise ValueError(f"Số thùng ({len(boxes)}) khác số đích ({len(targets)})")
    return Level(grid=grid, targets=targets, boxes=boxes, player=player, name=name, key=key)


def _inside(lines, x, y):
    """Ô trống (x, y) nằm trong bản đồ nếu có tường ở cả bên trái và bên phải trên cùng hàng."""
    row = lines[y]
    return "#" in row[:x] and "#" in row[x + 1:]


def xsb_rows(grid, player, boxes, targets):
    """Lưới -> các hàng ký tự XSB đầy đủ chiều rộng (dùng chung cho to_xsb và dataset RL)."""
    boxes, targets = set(boxes), set(targets)
    rows = []
    for y, row in enumerate(grid):
        s = ""
        for x, v in enumerate(row):
            c = (x, y)
            if v == WALL:
                s += "#"
            elif c == player:
                s += "+" if c in targets else "@"
            elif c in boxes:
                s += "*" if c in targets else "$"
            else:
                s += "." if c in targets else " "
        rows.append(s)
    return rows


def to_xsb(level):
    """Level -> XSB (bỏ các hàng tường thừa ở đầu)."""
    rows = [r.rstrip() for r in xsb_rows(level.grid, level.player, level.boxes, level.targets)]
    while rows and set(rows[0]) <= {"#"}:
        rows.pop(0)
    return "\n".join(rows).strip("\n") + "\n"


def classic_level(i):
    name, text = CLASSIC[i]
    return parse_xsb(text, name=f"{i + 1}. {name}", key=f"classic:{i + 1}")


# --------------------------------------------------------------- map tự tạo
def maps_dir():
    d = os.path.join(os.path.expanduser("~"), ".sokoban_py", "maps")
    os.makedirs(d, exist_ok=True)
    return d


def list_custom():
    try:
        return sorted(f for f in os.listdir(maps_dir()) if f.lower().endswith((".xsb", ".txt")))
    except OSError:
        return []


def load_custom(filename):
    path = os.path.join(maps_dir(), filename)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    base = os.path.splitext(filename)[0]
    return parse_xsb(text, name=base, key=f"custom:{base}")


def save_custom(name, xsb_text):
    safe = "".join(c for c in name if c.isalnum() or c in " _-").strip() or "map"
    path = os.path.join(maps_dir(), safe + ".xsb")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xsb_text)
    return safe + ".xsb"
