# Người 5 — Khi nào khách được cấp vé?

**Câu mở đầu:** “Payment xác nhận đã thu tiền. Booking kiểm tra đơn còn quyền giữ ghế hay không để quyết định cấp vé hoặc hoàn tiền.”

## Kiến trúc và luồng thực tế

**Xử lý hướng sự kiện.** Worker nhận `payment.succeeded` từ RabbitMQ rồi gọi `BookingService.payment_succeeded`. Booking khóa đơn trong PostgreSQL, đối chiếu số tiền và đọc trạng thái hiện tại. Các bước này vẫn chạy nếu khách đã đóng trình duyệt. [booking/api.py:124](../cinema/booking/api.py#L124) · [booking/services.py:695](../cinema/booking/services.py#L695)

| Mẫu thiết kế | Cách dùng và lý do | Mở mã nguồn |
|---|---|---|
| **State** | Cùng một sự kiện nhưng kết quả phụ thuộc trạng thái. Đơn còn hạn thì xét cấp vé. Đơn hết hạn hoặc đã hủy thì yêu cầu hoàn tiền. Đơn đã xác nhận thì bỏ qua cùng mã thanh toán và hoàn khoản thanh toán khác. Mỗi lớp trạng thái giữ quy tắc của mình. | [booking/domain.py:94](../cinema/booking/domain.py#L94) · [booking/services.py:701](../cinema/booking/services.py#L701) · [booking/services.py:709](../cinema/booking/services.py#L709) |
| **Builder** | Với mỗi ghế, `TicketBuilder` tạo dữ liệu vé gồm mã riêng, mã đơn, suất, ghế và tên khách tùy chọn. Bán ghế, xác nhận đơn và ghi các vé cùng một giao dịch để tránh tình trạng đã bán hai ghế nhưng chỉ lưu một vé. | [booking/domain.py:133](../cinema/booking/domain.py#L133) · [booking/services.py:711](../cinema/booking/services.py#L711) |
| **Observer** | Sau commit, Booking mới thông báo cho listener ghi log. Listener có lỗi cũng không hoàn tác vé đã cấp. Sơ đồ ghế cập nhật theo kênh riêng: PostgreSQL báo thay đổi theo suất, trình duyệt nhận tín hiệu qua SSE. | [booking/domain.py:154](../cinema/booking/domain.py#L154) · [booking/services.py:727](../cinema/booking/services.py#L727) · [booking/seat_updates.py:18](../cinema/booking/seat_updates.py#L18) · [web/app.js:1822](../cinema/web/app.js#L1822) |

## Hai tình huống dễ bị hỏi

- **Khách trả đúng hạn nhưng kết quả đến chậm?** Luồng web cho chờ thêm tối đa 60 giây, giới hạn bởi giờ chiếu. Trong khoảng này, tác vụ đối soát hỏi lại Payment để đơn vẫn có thể được xác nhận khi bản tin đến muộn. [booking/services.py:185](../cinema/booking/services.py#L185) · [booking/services.py:563](../cinema/booking/services.py#L563) · [booking/services.py:646](../cinema/booking/services.py#L646)
- **Hai nhân viên đủ quyền cùng soát một QR?** Sau khi kiểm tra phạm vi rạp như phần người 1, Booking dùng khóa dòng để xử lý lần lượt. Lượt đầu ghi thời điểm soát. Lượt sau thấy vé đã soát và nhận **409**. [Phân quyền theo rạp](thuyet-trinh-nguoi-1.md#chain-of-responsibility-tại-quầy-soát-vé) · [Khóa vé](../cinema/booking/repositories.py#L333) · [Handler ghi check-in](../cinema/booking/services.py#L623)
