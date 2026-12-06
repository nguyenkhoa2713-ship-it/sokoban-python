"""Logic cốt lõi của Sokoban (không phụ thuộc pygame)."""
from dataclasses import dataclass, field

GRID_SIZE = 20   # số ô mỗi hàng/cột
NUM_BOXES = 21   # số thùng
EMPTY, WALL, TARGET = 0, 1, 2
DIRS = ((0, -1), (0, 1), (-1, 0), (1, 0))
MAX_HISTORY = 150


@dataclass
class Level:
    grid: list                 # grid[y][x] in {EMPTY, WALL, TARGET}
    targets: list              # [(x, y), ...]
    boxes: list                # vị trí thùng ban đầu [(x, y), ...]
    player: tuple              # (x, y)
    solution: list = field(default_factory=list)   # [(dx, dy), ...] lời giải hoàn hảo
    name: str = ""             # tên hiển thị
    key: str = ""              # khóa lưu tiến độ/bảng xếp hạng, vd "classic:3"
    par: int = 0               # số bước tham chiếu để chấm sao (0 = không có)


class Game:
    def __init__(self, level: Level):
        self.level = level
        self.reset()

    def reset(self):
        lv = self.level
        self.boxes = set(lv.boxes)
        self.player = lv.player
        self.moves = 0
        self.history = []
        self.plan_index = 0        # đang đi tới đâu trong lời giải hoàn hảo
        self.deviated = False      # đã đi lệch lời giải chưa
        self.won = False
        self.last_move = None      # (người_từ, thùng_từ|None, thùng_đến|None) - để làm hiệu ứng
        self.serial = getattr(self, "serial", 0) + 1

    # ---- truy vấn ----
    def is_win(self):
        g = self.level.grid
        return all(g[y][x] == TARGET for x, y in self.boxes)

    def boxes_on_target(self):
        g = self.level.grid
        return sum(1 for x, y in self.boxes if g[y][x] == TARGET)

    def can_undo(self):
        return bool(self.history) and not self.won

    # ---- hành động ----
    def _snapshot(self):
        if len(self.history) > MAX_HISTORY:
            self.history.pop(0)
        self.history.append((self.player, frozenset(self.boxes), self.moves,
                             self.plan_index, self.deviated))

    def move(self, dx, dy):
        """Di chuyển/đẩy thùng. Trả về True nếu bước đi hợp lệ."""
        if self.won:
            return False
        grid = self.level.grid
        n = len(grid)
        px, py = self.player
        nx, ny = px + dx, py + dy
        if not (0 <= nx < n and 0 <= ny < n) or grid[ny][nx] == WALL:
            return False
        pushed = None
        if (nx, ny) in self.boxes:
            bx, by = nx + dx, ny + dy
            if not (0 <= bx < n and 0 <= by < n) or grid[by][bx] == WALL or (bx, by) in self.boxes:
                return False
            self._snapshot()
            self.boxes.remove((nx, ny))
            self.boxes.add((bx, by))
            pushed = ((nx, ny), (bx, by))
        else:
            self._snapshot()
        self.last_move = ((px, py), pushed[0] if pushed else None, pushed[1] if pushed else None)
        self.serial += 1
        self.player = (nx, ny)
        self.moves += 1

        sol = self.level.solution
        if not self.deviated and self.plan_index < len(sol):
            if (dx, dy) == sol[self.plan_index]:
                self.plan_index += 1
            else:
                self.deviated = True
        else:
            self.deviated = True

        if self.is_win():
            self.won = True
        return True

    def undo(self):
        if not self.can_undo():
            return False
        p, b, m, pi, dv = self.history.pop()
        self.player, self.boxes, self.moves = p, set(b), m
        self.plan_index, self.deviated = pi, dv
        self.last_move = None
        self.serial += 1
        return True
