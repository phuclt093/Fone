# Fone Browser

**Fone** là trình duyệt web siêu nhẹ, tập trung tối ưu **RAM**, **tốc độ phản hồi** và **không kéo giật hệ thống** (không dùng Electron, không nhúng cả nhân Chromium cồng kềnh).

## Điểm tối ưu nổi bật
- **Nhân System WebView gốc (WebKit2GTK 4.1 trên Linux):** khởi động tức thì, gọn nhẹ hơn nhiều lần so với các trình duyệt nhân Chromium truyền thống.
- **Tự ngủ đông tab nền (Tab Hibernation):** tab nền không dùng quá N phút (mặc định 5 phút) hoặc khi bấm nút **RAM** / `Ctrl+Shift+H` sẽ **giải phóng hẳn WebView khỏi RAM**, bấm lại là tự mở đúng trang cũ. Khi khôi phục phiên cũ, các tab nền cũng mở ở trạng thái ngủ đông để khởi động cực nhanh.
- **Chặn quảng cáo & tracker biên dịch C++ native (`UserContentFilter`):** chặn trực tiếp ở tầng mạng của WebKit trước khi tải JS/quảng cáo rác (cả mạng quảng cáo quốc tế & Việt Nam), giảm 30–60% RAM và tăng tốc tải trang.
- **Chế độ Siêu tiết kiệm RAM (Eco Mode):** thu gọn cache bộ nhớ (`DOCUMENT_VIEWER`), tắt page-cache phình to, chặn video tự phát và hạ mức ưu tiên CPU (`nice = 8`) của tiến trình WebKit con để không bao giờ làm lag máy.
- **Đo RAM thực tế trực tiếp:** đọc PSS/RSS từ `/proc` cho Fone + mọi tiến trình con WebKit, hiển thị ngay trên thanh công cụ.
- **Chế độ Siêu nhẹ theo từng tab (`⚡ Nhẹ`):** 1 bấm để tắt tải ảnh nặng trên tab hiện tại khi mạng yếu hoặc đọc báo.
- **Cửa sổ Ẩn danh (`🕵` / `Ctrl+Shift+N`):** dùng `WebContext.new_ephemeral()`, không lưu lịch sử hay cookie.

## Chạy nhanh trên Linux (Ubuntu / Linux Mint / Debian)

```bash
cd /home/phuclt/Projects/Fone
./fone
# Hoặc mở thẳng một trang web:
./fone https://lt-chipmunkt.pages.dev
```

Tạo lối tắt trong Menu Ứng dụng (mục Internet) và lệnh `fone`:
```bash
bash packaging/linux/install-desktop.sh
```

## Phím tắt tiện dụng
| Phím tắt | Chức năng |
|---|---|
| `Ctrl+T` | Mở tab mới |
| `Ctrl+W` | Đóng tab hiện tại (hoặc chuột giữa lên tab) |
| `Ctrl+Shift+T` | Mở lại tab vừa đóng |
| `Ctrl+L` | Nhảy tới thanh địa chỉ |
| `Ctrl+R` / `F5` | Tải lại / Dừng tải |
| `Ctrl+Shift+H` | **Ngủ đông ngay mọi tab nền (dọn RAM)** |
| `Ctrl+F` | Tìm kiếm trong trang (`Esc` để đóng) |
| `Ctrl+D` | Đánh dấu Bookmark |
| `Ctrl+Shift+N` | Mở cửa sổ Ẩn danh mới |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Phóng to / Thu nhỏ / 100% |
| `Alt+←` / `Alt+→` | Quay lại / Đi tiếp |
| `F12` | Mở Web Inspector (DevTools) |

## Kiểm thử
```bash
python3 -m unittest discover -s tests -v
```
