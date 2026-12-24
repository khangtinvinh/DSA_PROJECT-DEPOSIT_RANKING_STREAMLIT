# N5 DSA · Chiến dịch tiền gửi kỳ hạn

Ứng dụng mô phỏng cho bài nhóm DSA. Dùng Python 3.12. Giải nén toàn bộ ZIP trước khi chạy. Windows mở Mo_Streamlit.bat, lần đầu cần Internet để cài thư viện. Để dừng máy chủ nhấn Ctrl+C trong cửa sổ lệnh.

Giao diện Navy Cobalt. Tuyết rơi bật mặc định trong phiên mới. Có thể tắt trên thanh điều hướng. Trên điện thoại, vuốt ngang thanh menu để xem thêm trang.

Tuyết đọng trên mép khối nội dung đầu tiên của từng trang. Kéo chậm từ một điểm trên lớp tuyết để gom thành quả cầu. Kéo đến mép trái hoặc phải để quả cầu rơi xuống. Quét nhanh để tuyết tung lên rồi tan. Nhấn đúp quả cầu để thu nhỏ. Có thể dùng phím Tab chọn quả cầu, phím trái/phải để lăn và Enter để thu nhỏ. Khi bật chế độ giảm chuyển động của hệ điều hành, lớp tuyết ở trạng thái tĩnh và thao tác kéo vẫn hoạt động.

## Chạy bằng Terminal

Mở thư mục có app.py rồi chạy lần lượt

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Streamlit Community Cloud

Đưa **nội dung** thư mục vào gốc kho GitHub, gồm cả .streamlit/config.toml, views, assets và data. Tại https://share.streamlit.io chọn Create app, chọn kho, nhánh và app.py. Trong Advanced settings chọn Python 3.12 rồi Deploy. Nếu không tải được thư mục ẩn bằng giao diện web GitHub, tạo trực tiếp tệp .streamlit/config.toml và dán nội dung từ gói.

## Kịch bản trình diễn

1. Tổng quan hiển thị 500 dòng đầu tập xác thực, mã theo dòng dữ liệu và trạng thái giả lập. N5 DSA là tên minh họa.
2. Trong Hồ sơ khách hàng, tải CSV mẫu, thêm mã mới, tìm theo mã và thử cập nhật trạng thái. Tệp CSV dùng UTF-8, cột record_id, balance (EUR nguyên), previous (số nguyên không âm), poutcome (unknown, failure, success, other), housing và loan (yes hoặc no). contact_status tùy chọn nhận not_contacted, contacted hoặc declined. Nhập CSV thay thế toàn bộ danh sách sau xác nhận.
3. Chấm điểm một hồ sơ hoặc tải bảng điểm của cả phiên. Điểm CSV là xác suất 0–1, trên giao diện là phần trăm.
4. Tại Danh sách ưu tiên chọn K và đổi giữa Heap và Sorting. Thử ghi nhận kết quả rồi xem hồ sơ tiếp theo được đưa vào danh sách. Xuất Top-K để lấy danh sách gọi. Để lưu mọi thay đổi, xuất toàn bộ CSV tại Hồ sơ khách hàng trước khi tải lại hoặc đóng trang. Mỗi phiên có kho riêng.
5. Đánh giá mô hình dùng dữ liệu lịch sử cố định. Dữ liệu được chia ngẫu nhiên phân tầng theo subscribed với random_state=42 ở cả hai lần chia. Mô hình học trên 70% hồ sơ, 15% dùng minh họa và đo thời gian, 15% dùng kiểm thử. Tập kiểm thử được sắp lại theo chỉ mục gốc để so sánh với thứ tự nguồn. Đường đứt nét thể hiện tỷ lệ đăng ký chung của tập kiểm thử. Số dư, số lần liên hệ trước, thành công trước đây và hai trạng thái vay được chuẩn hóa trong cùng pipeline. Mã và nhãn đăng ký không tham gia chấm điểm.

## Nguồn

- [Bank Marketing](https://doi.org/10.24432/C5K306), Moro, Rita & Cortez (2014), UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Tệp bank-full.csv gốc. Ứng dụng tạo mã và trạng thái mô phỏng riêng.

- Logo tròn sử dụng ảnh nhóm cung cấp. Ảnh được đóng gói trong assets/team.webp và hiển thị cho người xem ứng dụng.

## Giao diện N5 DSA

Thanh điều hướng ngang ở đầu trang. Trên điện thoại vuốt ngang để mở các mục phía sau. Công tắc Tuyết rơi bật hoặc tắt hiệu ứng toàn màn hình. Chế độ giảm chuyển động của hệ điều hành được ưu tiên. Trước khi nâng cấp hãy xuất CSV và nhập lại vào phiên mới.
