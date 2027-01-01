# Nhận diện khi chia sẻ đường dẫn

Mỗi trang nội dung được phép mở có một khối HTML tĩnh trong head. Dùng chung tiêu đề, mô tả và ảnh cho Open Graph và Twitter Cards. Đường dẫn HTTPS dành cho mạng xã hội. Liên kết image_src tương đối giúp bộ thu thập tài nguyên của website tìm đúng PNG trong bản dựng cục bộ.

## Nguồn

- Hàm project trong __init__.py phục vụ trang chủ, ngõ vào, bài viết, trang Quarto cũ và vỏ khóa học. Hàm giữ nguyên phần thân, đọc canonical nếu có và từ chối bộ metadata khác đã tồn tại.
- Hai danh mục course_release_pages và course_release_gateways trong publish_public.yml quyết định các trang của đợt hiện hành. legacy.json liệt kê các trang cũ đang công khai ngoài hai danh mục tại mốc 14df9ce5. Khi thêm hoặc ngừng trang cũ, kiểm lại danh sách này. Không thêm trang giữ chỗ, 404 hoặc bản nháp. Chỉ thị robots độc lập với việc có thẻ. Không thay đổi robots để phục vụ việc chia sẻ.
- images.json ánh xạ hình sang các tệp trong images/share. Mỗi tên chứa 10 ký tự đầu của SHA-256. Chỉ dùng hình chuyên đề đã mở. Trang thông tin dùng biểu tượng Thốt trác 2.0. Hai bài Kiến tạo lấy hình từ chính bài. Trang chủ dùng tranh Hành trình trong kho zo_math_tai_nguyen cùng cấp.
- Sáu bố cục được chốt đã được đối chiếu SHA-256. Các ảnh khác được dựng bằng cùng quy tắc. Giữ vùng chính ở giữa khổ 1200 × 630.

## Vận hành

Khi có thay đổi hình, chạy từ gốc kho với Inkscape, FFmpeg và fontTools. Cần có hình sidebar-covers đã chuẩn hóa trong đầu ra khóa.

    python scripts/zo_python.py -B scripts/zo_share_art.py

Lệnh chỉ tạo bộ ảnh và chỉ mục. Các bước sinh trang chủ, Quarto và khóa học lấy lại metadata khi dựng trang. Khi đổi tên tệp ảnh cần đồng bộ các trang sử dụng ảnh đó và kiểm tra lại bằng các lệnh sau.

    python scripts/zo_python.py -B scripts/zo_share_check.py
    python scripts/zo_python.py -B scripts/zo_home.py --check
    python scripts/zo_python.py -B scripts/zo_home.py --check --page legacy
    python scripts/zo_python.py -B scripts/zo_course_site.py check --report _audit/share-official/check.json

Không dùng tài nguyên thử làm nguồn chính thức. Khi có chỉ thị xuất bản, phải bao gồm cả metadata của các trang cũ ngoài danh mục khóa, đối chiếu từng đường ảnh với tệp thực, giữ nguyên các đường dẫn bị khóa và chỉ thay phần đã chốt trên bản public. Kiểm thẻ trong ứng dụng nhận sau khi URL đã truy cập được.
