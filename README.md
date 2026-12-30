# Roblox Account Manager (Local)

Ứng dụng Windows chạy local để quản lý danh sách tài khoản Roblox và kiểm tra thông tin hồ sơ công khai qua các endpoint Roblox public web API.

## Có trong bản này
- SQLite local: lưu username, User ID, trạng thái hồ sơ, trạng thái game do người dùng xác nhận, ghi chú và lịch sử.
- Thêm/sửa/xóa tài khoản.
- Kiểm tra một tài khoản hoặc toàn bộ danh sách qua Roblox public API.
- Import/export CSV.
- Tìm kiếm và lọc theo trạng thái.
- Mở trang hồ sơ Roblox và mở game URL đã cấu hình.
- Ghi nhận kết quả vào game thủ công (vào được / không vào được / chưa kiểm tra).
- Tự động kiểm tra thông tin hồ sơ công khai theo lịch (không tự đăng nhập).
- Không cần API key, server, hosting hoặc dịch vụ trả phí.

## Giới hạn quan trọng
Ứng dụng **không tự đăng nhập tài khoản, không lưu mật khẩu/cookie/token, không tự vào/thoát game**. Roblox public API không xác nhận được mật khẩu có còn đúng hoặc người dùng có thực sự vào được game. Muốn kiểm tra khả năng đăng nhập/vào game, hãy dùng quy trình xác thực chính thức của Roblox và ghi nhận kết quả trong ứng dụng. Trạng thái `Profile OK` chỉ có nghĩa hồ sơ được API trả về, không phải xác nhận đăng nhập/game.

API public có thể thay đổi, giới hạn tốc độ hoặc tạm thời không phản hồi. Lỗi mạng/429 sẽ được ghi là `Unknown` hoặc `Rate limited`, không tự kết luận tài khoản bị ban.

## Cài đặt
1. Giải nén ZIP vào `C:\RobloxAccountManager` (hoặc thư mục project hiện tại).
2. Mở PowerShell tại thư mục đó.
3. Chạy:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\install.ps1
   ```
4. Ứng dụng sẽ cài môi trường `.venv` nếu chưa có và khởi chạy.

## Chạy lại
```powershell
.\.venv\Scripts\python.exe -m src.main
```

## CSV
Import hỗ trợ cột `username`, `user_id`, `notes`, `tags`.
Export xuất các trường quản lý, không xuất thông tin xác thực.

## Dữ liệu
Database mặc định: `data/accounts.sqlite3`
Cấu hình: `data/settings.json`
Log: `logs/app.log`

Các thư mục dữ liệu được ignore bởi `.gitignore` trong project mẫu. Không commit database thật hoặc thông tin tài khoản riêng tư lên GitHub.
