# Đưa lên PythonAnywhere (gói miễn phí)

1. Tạo tài khoản Beginner tại pythonanywhere.com.
2. Tab **Files**: tải `sokoban-web.zip` lên.
3. Mở **Bash console**:

       unzip sokoban-web.zip -d sokoban
       pip install --user -r sokoban/web/requirements.txt

4. Tab **Web** > Add a new web app > **Manual configuration** > chọn Python 3.
5. Mở file WSGI (link trong tab Web), thay hết bằng nội dung `web/pythonanywhere_wsgi.py`, đổi `TEN_CUA_BAN`.
6. Bật **Force HTTPS**, bấm **Reload**. Web ở `https://TEN_CUA_BAN.pythonanywhere.com`.

## Vận hành
- Gói miễn phí: web hết hạn sau 1 tháng, vào tab Web bấm gia hạn.
- Sao lưu: `python sokoban/web/backup.py`, rồi tải file trong `web/data` về máy.
- Cập nhật bản mới: tải zip lên, `unzip -o sokoban-web.zip -d sokoban`, bấm Reload. `web/data` không bị ghi đè.

## Quản trị
1. Tạo tài khoản của bạn trên web như người chơi bình thường.
2. Cấp quyền trên máy chủ: `python sokoban/web/make_admin.py TÊN_CỦA_BẠN` (thu quyền: thêm `--bo`).
3. Đăng nhập, bấm **Quản trị** cạnh tên (hoặc vào `/admin`). Tại đây bạn có thể:
   - Khóa hoặc mở khóa tài khoản. Người bị khóa bị đăng xuất ngay, không đăng nhập lại được và không còn trên bảng xếp hạng. Mở khóa thì ván cũ hiện lại.
   - Xóa từng ván, hoặc xóa mọi ván của một người.
   - Xóa map tự tạo của người khác (kèm mọi ván trên map đó).
   - Sắp xếp ván theo "bước/giây" để thấy ván nhanh bất thường (đỏ khi trên 6 bước/giây).
   - Xem nhật ký 30 thao tác quản trị gần nhất.
   - Map bị 3 người báo cáo sẽ tự ẩn (chỉ tính người đã thắng ít nhất một màn). Bạn khôi phục, ẩn hoặc xóa trong bảng map; map đã khôi phục không tự ẩn lại trừ khi tác giả sửa.
4. Quản trị viên không khóa được nhau. 

## Chống giải hộ
- Ván trên 16 bước mà nhanh hơn 8 bước/giây vẫn tính thắng nhưng không lên bảng xếp hạng. Đổi mức ở `MAX_SPEED` trong `web/core.py`.

## Quên mật khẩu
- Khi đăng ký, người chơi nhận mã khôi phục và tự đặt lại ở mục "Quên mật khẩu?". Tài khoản cũ tạo mã ở mục "Mã khôi phục" sau khi đăng nhập.
- Mất cả mã: chạy `python sokoban/web/reset_password.py TÊN`. Lệnh này cũng hủy mã khôi phục cũ.

## Đấu online

Hai người đăng nhập, một người bấm **Đấu online > Tạo phòng**, người kia nhập mã 5 ký tự rồi **Vào phòng**. Sau 3 giây đếm ngược cả hai đua giải cùng một màn, ai xong trước thắng. Máy chủ tự đi lại từng bước nên không khai láo được tiến độ. Phòng tự xóa sau 24 giờ và kết quả đấu không tính vào bảng xếp hạng.

Chạy trên máy mình: `python web/app.py`, rồi người kia vào bằng địa chỉ IP của máy bạn, ví dụ `HOST=0.0.0.0 python web/app.py` và mở `http://IP-máy-bạn:5000`. Hoặc mở hai trình duyệt (một cửa sổ thường, một cửa sổ ẩn danh) để tự thử.
