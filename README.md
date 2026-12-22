# Sokoban (Group 16)

Game đẩy thùng viết bằng Python, gồm hai bản dùng chung luật chơi, bộ sinh màn và bộ giải:
**pygame** (chơi trên máy) và **web** (Flask + SQLite, có tài khoản, xếp hạng, đấu online).

## Chạy
Bản pygame:

    pip install -r requirements.txt
    python main.py

Bản web, mở http://127.0.0.1:5000/ :

    pip install -r web/requirements.txt
    python web/app.py

Test (cần `pip install pytest`):

    python -m pytest

## Bản pygame
**Gameplay**: map ngẫu nhiên 20×20 (3 độ khó: Dễ 10 thùng / Trung bình 21 / Khó 28), 10 map cổ điển nhỏ,
map tự soạn; chấm 1–3 sao; gợi ý (H); chế độ Thường / Giới hạn giờ / Thử thách ngày / 2 người (lần lượt);
trình soạn map (vẽ, kiểm tra giải được, chơi thử, lưu/tải `.xsb`).

**AI** (nút "Thuật toán"): Lời giải sẵn, A*, A* nhanh, BFS, DFS, UCS, Greedy, IDA*, Hill Climbing,
Simulated Annealing, Q-learning (map rất nhỏ). Hiện số nút mở + thời gian; "Vùng tìm kiếm" tô heatmap.

**Kỹ thuật**: lưu kỷ lục + bảng xếp hạng (`~/.sokoban_py/save.json`), âm thanh tổng hợp bằng code
(không cần file), hiệu ứng trượt, solver chạy thread riêng, pytest.

## Bản web
- Màn cổ điển, ngẫu nhiên, thử thách ngày; hoàn tác, gợi ý, AI giải; đấu đôi trên một máy.
- Tài khoản, mã khôi phục, bảng xếp hạng, replay, so sánh thuật toán, thông số, chuỗi ngày, huy hiệu.
- Đấu online hai người (hỏi máy chủ mỗi giây); tải lại trang vẫn vào lại phòng.
- Tự tạo, chia sẻ, báo cáo map; trang quản trị tại `/admin`.
- Máy chủ tự đi lại từng bước khi nộp kết quả; xem gợi ý hoặc replay của người khác thì màn đó không xếp hạng.

Quản trị (tạo tài khoản trên web trước):

    python web/make_admin.py <tên>        # cấp quyền, thêm --bo để thu
    python web/reset_password.py <tên>    # đặt lại mật khẩu
    python web/backup.py                  # sao lưu database

## Phím tắt
Mũi tên/WASD di chuyển · Z tua lại · H gợi ý · Space bật/tắt AI · R chơi lại · M tắt/bật âm · Esc menu

## Cấu trúc
| Đường dẫn | Vai trò |
|---|---|
| `game.py`, `levels.py`, `levelgen.py` | luật chơi, đọc/ghi XSB, sinh map (dùng chung) |
| `search.py`, `rl.py`, `benchmark.py` | thuật toán giải, Q-learning, đo so sánh |
| `main.py`, `ui/` | bản pygame: `main.py` ghép các phần trong `ui/` (luồng chơi, AI, vẽ, soạn map) |
| `storage.py`, `audio.py` | lưu điểm, âm thanh của bản pygame |
| `web/app.py` | khởi tạo Flask |
| `web/core.py`, `web/database.py` | hàm dùng chung, bảng dữ liệu |
| `web/routes/` | API theo nhóm: tài khoản, ván chơi, map, thống kê, đấu online, quản trị |
| `web/static/` | giao diện web |
| `test_*.py`, `web/tests/` | pytest |
| `build_exe.py` | đóng gói bản pygame bằng PyInstaller |

## Kết quả so sánh thuật toán (đo thật, giới hạn 6 giây/lần, xem `benchmark_results/`)
- Map ≤ 3 thùng: mọi thuật toán đều giải trong vài mili-giây.
- Map 4 thùng ("Bốn góc"): A* (tối ưu số bước, 28 bước) mở ~17 800 nút (2,5 s); UCS và BFS lần lượt hết giờ
  và 3,2 s với lời giải dài hơn (42 bước, BFS tối ưu số lần đẩy chứ không phải số bước đi);
  A* nhanh chỉ ~21 nút cho cùng 28 bước; Greedy/IDA* ~12 nút nhưng lời giải dài (42 bước).
- Map 6 thùng ("Thử thách"): A*, BFS, UCS, DFS **không giải được** trong 6 s; Greedy (0,02 s), A* nhanh
  (0,19 s), IDA* (0,24 s) giải được. Hill Climbing và Annealing kẹt cực trị địa phương.
- Heuristic Hungarian giảm ~30 % số nút của A* so với Manhattan/khoảng cách đẩy (17 835 vs 25 555 nút ở map 4 thùng).
- Q-learning giải được map 1–3 thùng với lời giải ngắn nhất, nhưng số trạng thái tăng rất nhanh khi thêm thùng.

## Giới hạn đã biết
- "A*" không đảm bảo tối ưu tuyệt đối về số bước đi bộ (gộp trạng thái theo vùng người tới được).
- Khi người chơi đi lệch khỏi lời giải sẵn trên map 21 thùng, "A* nhanh" dùng trọng số 8 và giải lại được
  khoảng 9/20 ca còn cách đích 60-120 bước (đo trên 10 level, giới hạn 4 s/ca; trước đó chỉ 3/20).
  Các ca còn lại báo "không tìm thấy lộ trình" (bản web gốc cũng bị giới hạn tương tự).
- Chưa có: chơi qua mạng ở bản pygame (bản web đã có), DQN/mạng nơ-ron (chỉ Q-learning bảng + xuất dataset), bản WebAssembly (pygbag không
  hỗ trợ thread; bản web gốc là `index.html`).

## Số bước tham chiếu (par) và chấm sao
`best_solution` (search.py) chạy A* nhanh rồi A* chính xác và lấy lời giải ngắn nhất làm par. A* và UCS khóa
trạng thái theo cả vị trí người nên tối ưu số bước thật sự. Trước đây par lấy từ IDA* (tối ưu số lần đẩy) nên lỏng:
map 5 là 23 bước (tối ưu 13), map 6 là 26 (tối ưu 14), map 8 là 42 (tối ưu 28), map 9 là 397 (A* nhanh 254).
Sao đã lưu từ trước giữ nguyên cho tới khi bạn chơi lại màn đó.

## Lời giải của level sinh ngẫu nhiên
Bộ sinh dựng lời giải bằng cách đảo ngược các lần kéo thùng ngẫu nhiên nên thường có vòng thừa (thùng đẩy qua lại
rồi trở về cấu hình cũ). `trim_loops` (search.py) cắt các vòng đó: nếu cấu hình thùng lặp lại thì bỏ đoạn giữa, chỉ
cần kiểm tra người đi bộ tới được ô đứng của cú đẩy kế tiếp. Trên 60 level (Dễ/Trung bình/Khó x 20) lời giải ngắn
hơn trung bình 16,6 % (22 902 -> 19 102 bước), bố cục level không đổi, mọi lời giải đã được chơi lại để xác minh.
Số bước tham chiếu (par) chấm sao của các level này vì thế cũng chặt hơn.

## Gợi ý (H)
H không còn chỉ một mũi tên bước kế tiếp. Nó chỉ cả **cú đẩy kế tiếp**: khoanh vàng thùng cần đẩy, mũi tên vàng
trên thùng cho hướng đẩy, nét đứt vàng là đường đi bộ từ chỗ bạn đứng tới ô đứng để đẩy. Gợi ý lấy từ lời giải sẵn nếu bạn
chưa đi lệch, nếu không thì chạy A* nhanh. Nếu bạn đi tiếp trong lúc A* đang tìm, kết quả cũ bị bỏ (trước đây mũi tên có thể
chỉ theo vị trí cũ). Hàm `next_push` (search.py) có test riêng.

## Giới hạn của bản web
- Dùng tài khoản phụ để xem gợi ý hoặc replay rồi chép sang tài khoản chính vẫn được.
- Bộ đếm chống dò mật khẩu nằm trong bộ nhớ nên mất khi khởi động lại máy chủ.
