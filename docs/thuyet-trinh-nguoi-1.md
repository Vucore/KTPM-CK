# Người 1 — Kiến trúc hệ thống và phân quyền

**Câu mở đầu:** “Khi khách chọn ghế A5, Catalog biết phòng có ghế đó, còn Booking biết A5 của suất này đang trống, đang giữ hay đã bán.”

## Kiến trúc và luồng thực tế

Dự án tách thành ba dịch vụ FastAPI theo nghiệp vụ: **Catalog** quản lý phim, phòng và suất; **Booking** nhận yêu cầu từ web, giữ ghế và cấp vé; **Payment** xử lý thanh toán. Ba dịch vụ dùng các schema riêng trên PostgreSQL.

1. **Đọc sơ đồ ghế qua REST.** Trình duyệt cần biết ngay ghế nào còn trống. Booking lấy sơ đồ gốc từ Catalog, bổ sung các ghế còn thiếu vào dữ liệu của suất, rồi đọc trạng thái từng ghế để trả về. [booking/api.py:265](../cinema/booking/api.py#L265) · [booking/services.py:469](../cinema/booking/services.py#L469)
2. **Nhận kết quả qua sự kiện.** Booking gọi Payment để mở phiên. Sau khi thu tiền thành công, Payment ghi sự kiện vào outbox. Worker của Booking nhận `payment.succeeded` qua RabbitMQ để xét cấp vé. Cách này cho phép Payment hoàn tất giao dịch dù Booking chưa kịp xử lý kết quả. [booking/api.py:293](../cinema/booking/api.py#L293) · [payment/service.py:64](../cinema/payment/service.py#L64) · [booking/api.py:124](../cinema/booking/api.py#L124)

## Hai quyết định cần giải thích

| Kỹ thuật | Vì sao dùng ở đây? | Mở mã nguồn |
|---|---|---|
| **Application Factory và Dependency Injection** | `create_app` tập trung việc dựng ứng dụng. Tại đây, Booking truyền client, repository và chính sách giá vào `HoldSeatsUseCase`. Use case có thể dùng dependency thay thế khi kiểm thử. | [booking/api.py:99](../cinema/booking/api.py#L99) · [booking/api.py:110](../cinema/booking/api.py#L110) |
| **Phân quyền theo vai trò (RBAC)** | Khi sửa suất, Booking kiểm tra phiên đăng nhập và quyền ADMIN trước khi chuyển yêu cầu sang Catalog bằng khóa nội bộ. Catalog kiểm tra trùng phòng, tính cả 15 phút nghỉ. Người chưa đăng nhập nhận **401**, nhân viên thiếu quyền nhận **403**, lịch trùng nhận **409**. | [booking/api.py:176](../cinema/booking/api.py#L176) · [booking/api.py:390](../cinema/booking/api.py#L390) · [booking/services.py:30](../cinema/booking/services.py#L30) · [catalog/api.py:392](../cinema/catalog/api.py#L392) |

## Ví dụ nên trình bày — Quản trị viên xóa một suất đã bán vé

1. **Ai được xóa?** Booking yêu cầu vai trò `ADMIN` ngay tại route xóa suất. [booking/api.py:394](../cinema/booking/api.py#L394)
2. **Được phép xóa suất này chưa?** Booking kiểm tra có đơn đang giữ ghế còn hạn hoặc đã xác nhận hay chưa. Nếu có, Booking trả **409** ngay cả khi người gọi là quản trị viên. [booking/services.py:638](../cinema/booking/services.py#L638)
3. **Ai thực hiện việc xóa?** Khi kiểm tra đạt, Booking mới gọi Catalog vì Catalog sở hữu lịch chiếu. Ví dụ này cho thấy phân quyền trả lời “ai được thao tác”, còn quy tắc nghiệp vụ trả lời “trong trạng thái hiện tại có thể thao tác hay không”. [booking/api.py:396](../cinema/booking/api.py#L396)

## Chain of Responsibility tại quầy soát vé

1. **Phân công.** Admin chọn rạp cho nhân viên trong trang quản trị. Booking hỏi Catalog để kiểm tra mã rạp rồi lưu các cặp tài khoản–rạp trong `staff_cinemas`. [Booking API](../cinema/booking/api.py#L443) · [Migration 008](../migrations/008_staff_cinemas.sql)
2. **Kiểm tra quyền.** Khi check-in, Booking xác thực phiên và đọc mã rạp lưu trên đơn. `check_cinema_scope` trả **403** nếu nhân viên ngoài phạm vi hoặc chuyển tới `stamp_unused_ticket` khi đủ quyền. Admin được check-in ở mọi rạp và xử lý được vé cũ chưa có mã rạp. [Kiểm tra phạm vi rạp](../cinema/booking/services.py#L614)
3. **Ghi nhận soát vé.** Booking khóa dòng vé trong giao dịch. Handler cuối trả **409** nếu vé đã soát hoặc ghi thời điểm vào rạp. Tách hai handler giúp kiểm thử riêng quy tắc phạm vi rạp và quy tắc mỗi vé chỉ được soát một lần. [Xử lý check-in](../cinema/booking/services.py#L603) · [Handler ghi check-in](../cinema/booking/services.py#L623)

**Demo với cùng một QR.** Nhân viên ngoài phạm vi kiểm tra được thông tin vé và nhận **403** khi bấm check-in. Admin bổ sung rạp, nhân viên check-in thành công, rồi thử lại để thấy **409**. [Các thao tác demo](demo.md#demo-phân-quyền-soát-vé-theo-rạp)

## Hai câu dễ được hỏi

- **Tại sao vừa dùng REST vừa dùng RabbitMQ?** Khi mở sơ đồ ghế, khách cần kết quả ngay nên Booking chờ phản hồi REST từ Catalog. Khi thu tiền thành công, Payment có thể ghi nhận kết quả trước rồi gửi sự kiện để Booking cấp vé sau. Đổi lại, có một khoảng ngắn tiền đã thu nhưng vé chưa xuất hiện. [Sơ đồ luồng thanh toán](architecture.md)
- **Chạy hai lệnh terminal thì ba dịch vụ nằm ở đâu?** Một lệnh bật RabbitMQ, lệnh chạy `cinema.run` mở ba tiến trình Uvicorn. Với Docker Compose, ba ứng dụng đó chạy trong ba container riêng. Cách triển khai thay đổi, trách nhiệm và hợp đồng giao tiếp của chúng vẫn như trên. [run.py:13](../cinema/run.py#L13) · [compose.yaml:51](../compose.yaml#L51)

**Chuyển sang người 2:** “Đến đây Booking đã biết khách muốn ghế A5 của suất nào. Nếu hai khách cùng chọn A5 trong một giây thì ai giữ được? Phần database sẽ giải thích.”
