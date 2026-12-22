"""Hằng số: kích thước, thời gian, màu, chữ hướng dẫn."""
from levelgen import (DIFFICULTY)
from search import (ALGOS)

TILE_MAX = 48
BOARD = 600                         # vùng bàn cờ (pixel)
BX, BY = 20, 30                     # góc trên-trái vùng bàn cờ
W, H = 900, 660
PX = BX + BOARD + 30                # cột bên phải (panel)
PW = W - PX - 10
MAX_GEN_LEVEL = 20
SCAN_MS = 1300
AI_STEP_MS = 50
AI_TIME = 20.0
HINT_MS = 4000
ANIM_MS = 90

SOURCES = ["Ngẫu nhiên 20×20", "Cổ điển", "Map của tôi"]
DIFFS = list(DIFFICULTY.keys())
MODES = ["Thường", "Giới hạn giờ", "Thử thách ngày", "2 người"]
AI_CHOICES = ["Lời giải sẵn"] + ALGOS
LIMITS = {"name1": 16, "name2": 16, "ename": 20}

# Bảng màu
BG = (17, 24, 39)
PANEL = (31, 41, 55)
TXT = (243, 244, 246)
MUTED = (156, 163, 175)
WALL_O, WALL_I = (74, 85, 104), (45, 55, 72)
RED = (239, 68, 68)
BOX, BOX_L = (180, 83, 9), (120, 53, 15)
BOX_OK, BOX_OK_L = (16, 185, 129), (5, 150, 105)
BLUE, YELLOW, GREEN = (59, 130, 246), (250, 204, 21), (16, 185, 129)
BTN_YELLOW, BTN_BLUE, BTN_RED = (202, 138, 4), (37, 99, 235), (220, 38, 38)
BTN_PURPLE, BTN_GRAY, BTN_DARK, BTN_GREEN = (147, 51, 234), (107, 114, 128), (75, 85, 99), (5, 150, 105)
STAR_ON, STAR_OFF = (250, 204, 21), (75, 85, 99)

GUIDE = [
    ("Mục tiêu", [
        "Đẩy tất cả thùng gỗ (nâu) vào các ô đích (vòng tròn đỏ). Thùng đúng đích chuyển xanh lá.",
        "Chỉ có thể ĐẨY thùng, không thể kéo."]),
    ("Điều khiển", [
        "Mũi tên hoặc W, A, S, D: di chuyển.  Z: tua lại.  R: chơi lại.  Esc: về menu.",
        "H: gợi ý cú đẩy kế tiếp (khoanh thùng, mũi tên hướng đẩy, nét đứt là đường tới ô đứng).  Space: bật/tắt AI.  M: bật/tắt âm thanh."]),
    ("Chế độ", [
        "Thường: chơi tự do, được chấm 1-3 sao theo số bước so với lời giải tham chiếu.",
        "Giới hạn giờ: phải xong trước khi hết giờ.  Thử thách ngày: cùng một map cho mọi người trong ngày.",
        "2 người: lần lượt từng người chơi cùng một map, ít bước hơn thắng (không dùng AI/gợi ý)."]),
    ("AI & thuật toán", [
        "Nút Thuật toán đổi giữa: Lời giải sẵn, A*, A* nhanh, BFS, DFS, UCS, Greedy, IDA*, Hill Climbing,",
        "Annealing, Q-learning (chỉ map rất nhỏ). Sau khi chạy hiện số nút đã mở và thời gian.",
        "Nút Vùng tìm kiếm tô màu các ô mà thuật toán đã thử đặt thùng vào (càng đậm càng nhiều).",
        "Dùng AI hoặc gợi ý thì ván không được tính kỷ lục/bảng xếp hạng."]),
    ("Soạn map", [
        "Vẽ map trong Soạn map, bấm Kiểm tra để xem có giải được không, Chơi thử, rồi Lưu.",
        "Map lưu dạng .xsb trong thư mục " + "~/.sokoban_py/maps (có thể thêm file .xsb của bạn vào đó)."]),
]


# ============================================================ tạo màn chơi (thread)
