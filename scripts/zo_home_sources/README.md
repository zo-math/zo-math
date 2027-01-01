# Trang chủ ZO Math

Bản cục bộ hiện hành http://127.0.0.1:8916/docs/index.html

## Khung tương tác

Phần nền thấy được của nút biểu tượng là hình tròn 32 px, nét hình nằm trong ô 18 px đặt giữa. Vùng bấm tối thiểu 44 px được mở rộng trong suốt. Với chữ đứng riêng, dùng đệm dọc 0,25 em và ngang 0,5 em trên dòng cao 1,5 em. Với liên kết trong đoạn, đệm dọc 0,14 em và ngang 0,22 em để không che chữ bên cạnh. Bo góc 0,375 em. Khi rê chuột chỉ đổi màu. Khi dùng Tab giữ viền lấy nét. Thẻ, hàng tìm kiếm và nút có nền cố định giữ hình dạng của thành phần.

Khung mới dùng `assets/zo_site/site.css`. Kiểm cả HTML do Quarto sinh, thanh bài viết, mục lục, trích dẫn, tải PDF và liên kết cuối bài. Biểu tượng mắt xích được tắt ở `_quarto.yml`. Không xóa ID đề mục hoặc URL chứa dấu #.

Trang Quarto cũ và ngõ vào các ấn bản dùng `legacy.css`. Bộ dựng ghép bảng màu chính thức vào tệp này. Sau khi Quarto chạy, chỉ xử lý những trang vừa dựng. Để cập nhật giao diện trên HTML cũ tại máy, dùng `python scripts/zo_python.py -B scripts/zo_home.py --build --page legacy`. Kiểm bằng `--check --page legacy`. Khóa Ôn toán 2027 có cổng tài nguyên riêng `zo_course_site.py assets --section course-hover`.

Khi thay đổi tương tác, chạy `python scripts/zo_python.py -B scripts/zo_home_sources/check_interactions.py` để phát hiện trang chưa nhận quy tắc hoặc bị sinh lại mắt xích. Kiểm trực quan riêng trên PC và mobile.

Chạy từ gốc kho. Trang chủ, [Phổ thông](pho_thong.md), Khóa học, Đi tìm, Kiến tạo và Công cụ dùng chung khung này.

```powershell
python scripts/zo_python.py -B scripts/zo_home.py --build
python scripts/zo_python.py -B scripts/zo_home.py --check
python scripts/zo_python.py scripts/zo_html_preview.py --page docs/index.html --port 8916 --no-browser
```

- Biên tập nội dung hiển thị trong khối HTML duy nhất của `index.qmd`. Khung dùng chung nằm ở `shell.html.in`. `anchors.html.in` chỉ hiện liên kết khi người đọc mở neo cũ.
- Sửa giao diện và phim tại `assets/zo_site/`. Dùng bản WebM và ảnh chờ của phim Thốt trác. Logo, biểu tượng, phông và ảnh băng gôn lấy từ tài sản gốc đã quản lý.
- `zo_home.py` dùng cùng hàm `stylesheet` với Ôn toán 2027 để đọc 22 màu. Kênh mạng xã hội lấy từ `_quarto.yml`, mã đo lường lấy từ `assets/html/web-analytics.html`.
- Dựng trên cây website local hiện hành. Chỉ mục tên trang rút gọn từ `docs/search.json` của Quarto, giới hạn trong những HTML đang có. Nếu chưa có chỉ mục, chỉ tìm các trang liên kết trực tiếp. Chạy lại sau khi cập nhật chỉ mục. Khi mở tìm kiếm, worker dùng Fuse.js và search.json của Quarto để tìm cả đề mục lẫn nội dung. Chỉ trả liên kết đến trang có trong pages.json. Nếu chỉ mục đầy đủ không tải được, tìm theo tên vẫn hoạt động.
- Quarto gọi `--post-render` cho các trang được dựng, gồm trang chủ, Phổ thông, Khóa học, Đi tìm, Kiến tạo, Công cụ và [hai bài Kiến tạo](kien_tao.md). Lệnh riêng `--build` không dựng lại các trang con. Không sửa tay đầu ra trong `docs/`.

Dùng `--page` với lệnh dựng và kiểm tra để cập nhật riêng từng trang.

| Trang | Tham số | Nguồn |
|---|---|---|
| Khóa học | `courses` | `content/khoa_hoc/index.qmd` |
| Đi tìm | `di_tim` | `content/di_tim/index.qmd` |
| [Kiến tạo](kien_tao.md) | `kien_tao` | `content/kien_tao/index.qmd` |
| Công cụ | `cong_cu` | `content/cong_cu/index.qmd` |
| Giới thiệu | `about` | `content/about.qmd` |
| Triết lí và định hướng | `philosophy` | `content/triet_li_va_dinh_huong.qmd` |
| Liên hệ | `contact` | `content/contact.qmd` |
| Bảo trợ | `support` | `content/support/donate.qmd` |
| Cảm ơn | `thanks` | `content/support/thanks.qmd` |
| Shop | `shop` | `content/shop/index.qmd` |

## Các trang ở chân trang và trang Cảm ơn

Dùng `--page footer` để dựng hoặc kiểm cả sáu trang. Dùng `--page thanks` cho riêng trang Cảm ơn. Kiểm tra đường vào từ mục Ghi danh người bảo trợ trên trang Bảo trợ và liên kết trở về.

Bộ dựng `footer.py` dùng Pandoc trên PATH để đọc Markdown tĩnh trong QMD, tạo mục lục từ các đề mục và ghép vào khung trang chủ. Không cần HTML cũ. Phần sau khi Quarto dựng cũng dùng cùng hàm cho các trang tương ứng. Giữ nguyên ID đề mục khi sửa tiêu đề để đường dẫn cũ tiếp tục hoạt động.

Giao diện dùng `assets/zo_site/about.css` và `about.js`. Ảnh QR, thông tin chuyển khoản và email lấy từ nguồn từng trang. Kiểm tra các nút sao chép sau khi sửa bảng hoặc địa chỉ.

```powershell
python scripts/zo_python.py -B scripts/zo_home.py --build --page footer
python scripts/zo_python.py -B scripts/zo_home.py --check --page footer
```
