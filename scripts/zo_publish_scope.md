# Chọn phạm vi phát hành ZO Math

Chạy từ gốc kho theo quy trình trong [Quy trình xuất bản website](../quy_trinh_xay_dung/quy_trinh_xuat_ban_website.md). Chọn cấp nhỏ nhất đủ cho thay đổi. Mọi đường dẫn tệp dưới đây đều tính từ `docs/` và phân biệt chữ hoa, chữ thường.

| Cấp | Khi dùng | Phạm vi |
|---|---|---|
| `--asset` | Thay phim, ảnh chờ, phông, CSS hoặc JS ở URL đã công khai | Chỉ thay tệp được liệt kê. Không thêm, xóa, đổi HTML hay chỉ mục. Tệp dùng chung có thể thay đổi cách hiển thị trên mọi trang đang dùng nó. |
| `--page` | Sửa HTML hoặc thêm tài nguyên do trang tham chiếu | Chọn từng trang và phụ thuộc. Kiểm tra chỉ mục và chặn thay đổi tài nguyên chung nếu thiếu trang liên quan. |
| `--site` | Đồng bộ các ngõ vào và khóa học theo cấu hình công khai | Ghép `course_release_gateways` và `course_release_pages` với cây công khai. Giữ các trang ngoài đợt, áp dụng quy tắc giữ kín học liệu và ngưng PDF. Không lấy toàn bộ thư mục `docs/`. |

## Thử mà không xuất bản

```powershell
python scripts/zo_python.py -B scripts/zo_publish.py plan --asset assets/zo_site/thot-trac.webm --asset assets/zo_site/thot-trac.webp
python scripts/zo_python.py -B scripts/zo_publish.py check --asset assets/zo_site/thot-trac.webm --asset assets/zo_site/thot-trac.webp
python scripts/zo_python.py -B scripts/zo_publish.py check --page content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/cach-hoc.html
python scripts/zo_python.py -B scripts/zo_publish.py check --site
```

`plan --asset` so sánh nhanh dung lượng và SHA-256. `check` theo cấp thử trên bản tạm rồi tự dọn. Các lệnh này dùng nhánh công khai cục bộ đang sạch, không liên hệ máy chủ Git, không sửa cây công khai và không dựng lại học liệu. Có thể thêm `--report _audit/ten-moi.json` để lưu đối chiếu. Kiểm các danh sách thêm, sửa, xóa và số tệp giữ nguyên. Báo cáo thử không cấp quyền phát hành.

## Khi có lệnh phát hành

1. Kiểm tra nguồn và nhánh đích theo quy trình chính thức. Chạy `prepare` thay cho `check` với đúng các cờ phạm vi đã thử và bỏ cờ báo cáo thử. Bước này có thay đổi cây làm việc công khai cục bộ và giữ bản sao khôi phục.
2. Chạy `python scripts/zo_python.py -B scripts/zo_publish.py validate`. Dừng nếu sai phạm vi hoặc tệp đã đổi. Đồng bộ đúng nhánh nguồn được phép trước khi xuất bản.
3. Chỉ khi được phép, chạy `python scripts/zo_python.py -B scripts/zo_publish.py publish` với cùng cấu hình. Không truyền thêm cờ chọn tệp. Kiểm tra địa chỉ công khai sau triển khai.
