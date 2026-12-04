# Design pattern trong code

| Pattern | Lớp và vai trò | Kiểm tra |
|---|---|---|
| Strategy | `Pricing` chọn `WeekdayPricing` hay `WeekendPricing`. | Unit test ngày chiếu theo giờ Việt Nam. |
| State | Đơn: `HeldState`, `ConfirmedState`, `ExpiredState`, `CancelledState` tự xử lý thanh toán qua context `BookingSettlement` và trả trạng thái kế tiếp. Vé: `IssuedTicketState`, `CheckedInTicketState` quyết định soát vé theo khung giờ chiếu. | Đúng hạn, trễ hạn, giao trùng, thanh toán lần hai, soát sớm, soát muộn và soát lại. |
| Builder | `TicketBuilder` tạo dữ liệu vé, hỗ trợ tên khách tùy chọn. | Xem vé QR có hoặc thiếu tên. |
| Adapter | `DemoPaymentAdapter` đổi mã kết quả `DemoProcessor` về giao diện `PaymentGateway`. | Chạy thành công, từ chối và hoàn tiền. |
| Observer | `BookingObservers` gọi `log_confirmation` sau commit; cập nhật ghế qua PostgreSQL LISTEN/NOTIFY và SSE. | Giao diện nhận tín hiệu cập nhật ghế qua SSE và log ghi số ghế bán. |

`cinema.booking.api.create_app` khởi tạo và truyền các dependency vào constructor. Ví dụ `HoldSeatsUseCase(db, bookings, seats, pricing, catalog, hold_seconds)`. Use case quyết định điều kiện giữ ghế, `BookingRepository` và `ScreeningSeatRepository` thao tác SQL trong transaction mà use case mở.

Phần tài khoản dùng cùng cách tổ chức. `AuthService` nhận `Database`, `AccountRepository` và bộ băm mật khẩu qua constructor. Service xử lý đăng ký, giới hạn lượt thử và vòng đời phiên. Repository chứa truy vấn PostgreSQL. Checkout dùng các bước giữ ghế, báo giá và chốt đơn trước khi tạo phiên thanh toán.

## State trong bước xác nhận đơn và soát vé

`BookingService.payment_succeeded` không còn rẽ nhánh theo trạng thái. Service khóa đơn, tạo `BookingSettlement` rồi gọi `STATES[status].on_payment(...)`. Mỗi State tự chọn thao tác trên context và trả về trạng thái kế tiếp.

| Trạng thái đơn | Khi nhận `payment.succeeded` | Thao tác trên `BookingSettlement` | Trạng thái kế tiếp |
|---|---|---|---|
| `HELD`, còn hạn | Thanh toán đúng hạn | `confirm()`: bán ghế, `TicketBuilder` tạo một vé cho mỗi ghế, cộng điểm | `CONFIRMED` |
| `HELD`, hết hạn | Thanh toán đến muộn | `expire()` nhả ghế và hoàn điểm, `refund()` | `EXPIRED` |
| `CONFIRMED`, cùng payment | RabbitMQ giao trùng | Không làm gì | `CONFIRMED` |
| `CONFIRMED`, payment khác | Khách trả hai lần | Chỉ `refund()` khoản thứ hai, không hoàn điểm | `CONFIRMED` |
| `EXPIRED`, `CANCELLED` | Đơn đã đóng | `refund()` | Giữ nguyên |

`BookingObservers.notify` chạy sau khi transaction commit, nên observer không bao giờ thấy một đơn bị rollback.

Vé có vòng đời riêng `ISSUED → CHECKED_IN`. `check_in_ticket` lấy `ticket_state(ticket)` và gọi `check_in(ticket, now, window)`. `IssuedTicketState` chỉ cho soát trong `CheckInWindow`, mặc định từ 30 phút trước đến 30 phút sau giờ chiếu (`CHECKIN_OPENS_MINUTES`, `CHECKIN_CLOSES_MINUTES`). `CheckedInTicketState` từ chối soát lại. Mọi lần từ chối trả `409` kèm lý do.

## Phần tính giá và quản trị

`CheckoutService` là application service điều phối báo giá và chốt đơn; `CheckoutPricing` chứa công thức tính tổng độc lập DB. Strategy ngày thường/cuối tuần vẫn nằm ở `Pricing`. SQL chốt tùy chọn nằm trong `BookingRepository.finalize_options`. Không còn CheckoutFacade hoặc endpoint checkout cũ.

Router Admin chỉ gọi `AdminService`. Service được truyền AuthService, CatalogClient và BookingService qua constructor (Dependency Injection). Repository đóng gói SQL; CatalogClient chuyển lời gọi nghiệp vụ sang REST. RBAC là cơ chế phân quyền; không coi là một design pattern. Không thêm Command hoặc audit log.
