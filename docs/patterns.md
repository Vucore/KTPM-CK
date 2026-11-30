# Design pattern trong code

| Pattern | Lớp và vai trò | Kiểm tra |
|---|---|---|
| Strategy | `Pricing` chọn `WeekdayPricing` hay `WeekendPricing`. | Unit test ngày chiếu theo giờ Việt Nam. |
| State | `HeldState`, `ConfirmedState`, `ExpiredState` trả hành động phù hợp khi nhận thanh toán. | Kiểm tra đúng hạn, trễ hạn và giao lại. |
| Builder | `TicketBuilder` tạo dữ liệu vé, hỗ trợ tên khách tùy chọn. | Xem vé QR có hoặc thiếu tên. |
| Adapter | `DemoPaymentAdapter` đổi mã kết quả `DemoProcessor` về giao diện `PaymentGateway`. | Chạy thành công, từ chối và hoàn tiền. |
| Facade | `CheckoutFacade` gọi use case giữ ghế, sau đó tạo phiên Payment. | Gửi lại cùng khóa và nhận cùng đơn, cùng phiên. |
| Observer | `BookingObservers` gọi listener `log_confirmation` sau commit. Sơ đồ ghế nhận thay đổi qua PostgreSQL `LISTEN/NOTIFY` và SSE. | Xác nhận đơn rồi xem log và trạng thái ghế trên giao diện. |
| Chain of Responsibility | Trong chuỗi check-in, `check_cinema_scope` kiểm tra quyền theo rạp rồi chuyển tác vụ cho `stamp_unused_ticket` nếu được phép. Mỗi bước có thể kết thúc yêu cầu theo quy tắc của mình. | Soát cùng một vé với nhân viên sai rạp, nhân viên đúng rạp và lặp lại sau khi thành công. |

`cinema.booking.api.create_app` khởi tạo và truyền các dependency vào constructor. Ví dụ `HoldSeatsUseCase(db, bookings, seats, pricing, catalog, hold_seconds)`. Use case quyết định điều kiện giữ ghế, `BookingRepository` và `ScreeningSeatRepository` thao tác SQL trong transaction mà use case mở.

Phần tài khoản dùng cùng cách tổ chức. `AuthService` nhận `Database`, `AccountRepository` và bộ băm mật khẩu qua constructor. Service xử lý đăng ký, giới hạn lượt thử và vòng đời phiên. Repository chứa truy vấn PostgreSQL. `CheckoutFacade` vẫn điều phối giữ ghế và tạo phiên thanh toán, với người đặt được truyền từ Booking API.

## Chain of Responsibility trong luồng soát vé

FastAPI xác thực phiên và kiểm tra vai trò bằng `Depends`. Trong giao dịch, `BookingService.check_in_ticket` khóa tài khoản và vé rồi gọi `check_cinema_scope`. Handler này có thể trả `403` hoặc gọi handler tiếp theo qua `next_handler`. `stamp_unused_ticket` trả `409` nếu vé đã soát. Với vé chưa soát, handler ghi check-in. Quy tắc phạm vi rạp nằm trong handler kiểm tra quyền và quy tắc vé đã sử dụng nằm trong handler ghi check-in. [Kiểm tra vai trò](../cinema/booking/api.py#L183) · [Các handler check-in](../cinema/booking/services.py#L603)
