# Chọn Suất — Phân công thuyết trình kiến trúc và xử lý nghiệp vụ

Năm phần đi theo vòng đời của một đơn vé. Người 1 xác định dịch vụ nào chịu trách nhiệm, người 2 bảo đảm ghế chỉ thuộc một đơn, người 3 chốt số tiền, người 4 chuyển kết quả thanh toán, người 5 quyết định cấp vé hay hoàn tiền.

| Thành viên | Vai trò trong bài thuyết trình | Câu hỏi trọng tâm |
|---|---|---|
| 1 | Kiến trúc hệ thống, Catalog và phân quyền | Một yêu cầu từ trình duyệt đi qua những dịch vụ nào, và ai được phép thực hiện? |
| 2 | Thiết kế cơ sở dữ liệu và kiểm soát đồng thời | Hai khách cùng chọn A5 của một suất thì PostgreSQL bảo đảm điều gì? |
| 3 | Nghiệp vụ đặt vé, tính giá và checkout | Từ ghế vừa chọn, Booking tính và chốt số tiền phải trả như thế nào? |
| 4 | Dịch vụ Payment và giao tiếp bất đồng bộ | Khi đã thu tiền nhưng RabbitMQ tạm dừng, kết quả thanh toán được lưu ở đâu? |
| 5 | Vòng đời đơn, phát hành vé và soát vé | Khi nào khách thực sự có vé, và điều gì xảy ra nếu kết quả thanh toán đến muộn hoặc đến hai lần? |

## Người 1 — Kiến trúc hệ thống, Catalog và phân quyền

**Phạm vi phụ trách.** Dùng hai chức năng đọc lịch chiếu và quản lý suất để giải thích ranh giới dịch vụ, quyền của người dùng và quyền gọi API nội bộ.

| Chủ đề | Nội dung người trình bày cần liên hệ với mã nguồn |
|---|---|
| Kiến trúc | Ba dịch vụ FastAPI chạy độc lập. Booking là điểm vào của web. REST phục vụ các thao tác cần phản hồi ngay, RabbitMQ chuyển kết quả xử lý giữa Booking và Payment. |
| Mẫu thiết kế | **Chain of Responsibility** kiểm tra phạm vi rạp rồi chuyển cho handler ghi check-in. **Application Factory** và **Dependency Injection** tập trung việc dựng ứng dụng và truyền client, repository vào nơi sử dụng. |
| Công nghệ | FastAPI định nghĩa route và kiểm tra quyền qua `Depends`. HTTPX gửi yêu cầu giữa dịch vụ. Pydantic kiểm tra cấu trúc dữ liệu đầu vào. |
| Kỹ thuật | Tách kiểm tra vai trò người dùng (RBAC), quyền sở hữu đơn và xác thực lời gọi nội bộ bằng `X-Internal-Key`. Minh họa bằng một lần quản trị viên sửa suất qua Booking. |

- **Ranh giới dịch vụ.** Booking phục vụ giao diện web và API công khai. Catalog quản lý phim, rạp, phòng, lịch chiếu, ghế gốc, bắp nước và ưu đãi. Payment quản lý phiên thanh toán và hoàn tiền. Khi khách mở một suất, Catalog cung cấp cấu hình phòng, còn Booking trả trạng thái ghế theo suất đó.
- **Kiểu giao tiếp.** Booking gọi Catalog qua REST để lấy dữ liệu cần hiển thị ngay. Booking cũng gọi Payment qua REST để mở phiên. Kết quả thu tiền và yêu cầu hoàn tiền đi qua RabbitMQ. Chỉ ra trên sơ đồ hai thời điểm khác nhau: Payment ghi nhận đã thu tiền và Booking xác nhận đã bán vé.
- **Tài khoản và phân quyền.** Booking dùng cookie để nhận diện trình duyệt của khách hoặc phiên đăng nhập. Chủ đơn xem lịch sử và vé của mình. `STAFF` tra đơn và vé, rồi chỉ check-in ở rạp được giao. `ADMIN` quản lý danh mục, vai trò và phân công rạp, đồng thời có quyền check-in ở mọi rạp.
- **Trường hợp sửa lịch.** Catalog kiểm tra hai suất trong cùng phòng có chồng thời gian hay không, tính cả khoảng nghỉ 15 phút. Khi xóa suất, Booking kiểm tra suất còn đơn đang giữ hoặc đã xác nhận trước khi gọi Catalog. Hai quy tắc được đặt ở hai dịch vụ vì cần hai nguồn dữ liệu khác nhau. Các lệnh quản trị gửi sang Catalog mang khóa nội bộ.
- **Quyết định thiết kế.** Dùng hàm `create_app` để giải thích Dependency Injection. Booking khởi tạo client, repository và service rồi truyền chúng qua constructor. Nhờ đó, kiểm thử có thể thay thành phần truy cập dữ liệu mà vẫn chạy qua các route thật.

**Minh họa.** Dùng một vé rạp A để thử check-in khi nhân viên chỉ được giao rạp B. Sau khi Admin thêm rạp A, dùng cùng phiên nhân viên để check-in lại. Giải thích vì sao Booking gọi Catalog khi lưu phân công và có đủ dữ liệu cục bộ để quyết định khi check-in. [Tài liệu người 1](thuyet-trinh-nguoi-1.md) · [Sơ đồ kiến trúc](architecture.md) · [Kịch bản demo](demo.md#demo-phân-quyền-soát-vé-theo-rạp)

## Người 2 — Thiết kế cơ sở dữ liệu và kiểm soát đồng thời

**Phạm vi phụ trách.** Giải thích mô hình dữ liệu trên một PostgreSQL với ba schema nghiệp vụ. Khi vẽ sơ đồ quan hệ, cần phân biệt khóa ngoại trong từng schema với mã định danh dùng để đối chiếu giữa các dịch vụ.

| Chủ đề | Nội dung người trình bày cần liên hệ với mã nguồn |
|---|---|
| Kiến trúc | Mỗi dịch vụ sở hữu một schema trong PostgreSQL. Booking giữ trạng thái ghế theo suất và dùng một giao dịch cục bộ cho cả nhóm ghế. |
| Mẫu thiết kế | **Repository**: `ScreeningSeatRepository` đóng gói SQL khóa, giữ, bán và trả ghế. `HoldSeatsUseCase` quyết định ranh giới giao dịch và xử lý xung đột. |
| Công nghệ | PostgreSQL thực thi ràng buộc, khóa và chỉ mục. Psycopg gửi câu lệnh SQL, còn `psycopg_pool.ConnectionPool` tái sử dụng kết nối cho các yêu cầu. [Lớp Database](../cinema/common.py) |
| Kỹ thuật | Khóa dòng theo thứ tự nhãn ghế để giảm nguy cơ deadlock. Khóa chính ghép xác định ghế theo suất, ràng buộc `UNIQUE` ngăn cấp vé trùng, chỉ mục từng phần hỗ trợ tìm đơn hết hạn. |

| Schema | Bảng và quan hệ nên đưa lên sơ đồ |
|---|---|
| `cinema_catalog` | `screenings` tham chiếu phim và phòng. Ghế gốc trong `seats` được nhận diện bằng cặp phòng và nhãn ghế. Phòng có thể dùng lại cho nhiều suất. |
| `cinema_booking` | `screening_seats` lưu trạng thái của từng ghế theo suất, với khóa chính `(screening_id, label)`. Một đơn trong `bookings` có thể có nhiều `tickets`. Ràng buộc duy nhất `(screening_id, seat)` trên vé ngăn cấp hai vé cho cùng ghế của một suất. Schema này còn lưu tài khoản, phiên đăng nhập, lịch sử đơn và giao dịch điểm. |
| `cinema_payment` | `payments.booking_id` là duy nhất, nên mỗi đơn có tối đa một phiên thanh toán. Một phiên có thể có nhiều lần thử trong `attempts`. Khóa chính `refunds.payment_id` giới hạn một bản ghi hoàn tiền cho mỗi phiên. |

- **Repository.** Theo lời gọi từ `HoldSeatsUseCase` tới `ScreeningSeatRepository.lock`. Use case mở giao dịch và quyết định có chấp nhận cả nhóm ghế hay không. Repository thực hiện truy vấn và khóa các dòng bằng `ORDER BY label FOR UPDATE`.
- **Tối ưu truy vấn và phạm vi khóa.** Cặp khóa chính suất–nhãn ghế cho phép xác định đúng các dòng cần khóa. Các yêu cầu khóa theo cùng thứ tự nhãn để giảm nguy cơ chờ khóa vòng. Chỉ mục từng phần `booking_due_idx` chỉ chứa đơn `HELD`, giúp tác vụ dọn tìm các đơn đến hạn. Khi nhả ghế, câu lệnh cập nhật kiểm tra cả mã đơn để tránh giải phóng nhầm ghế đã cấp lại.
- **Tính nguyên tử.** Đơn, các ghế được giữ và liên kết lịch sử được ghi trong cùng giao dịch. Nếu một ghế đã bán hoặc vẫn thuộc lượt giữ còn hạn của khách khác, toàn bộ yêu cầu bị từ chối. Booking dùng thời gian của PostgreSQL để xét hạn.

**Minh họa.** Hai khách cùng yêu cầu A5 thì một người nhận HTTP 201, người còn lại nhận 409. Sau đó thử đặt cả A4 và A5: dù A4 đang trống, yêu cầu thất bại và A4 vẫn trống. Dùng ví dụ này để giải thích vì sao cần cả khóa dòng lẫn giao dịch. [Migration Catalog](../migrations/001_catalog.sql) · [Migration Booking](../migrations/002_booking.sql) · [Migration Payment](../migrations/003_payment.sql) · [Repository giữ ghế](../cinema/booking/repositories.py) · [Kiểm thử tranh ghế](../tests/test_checkout.py)

## Người 3 — Nghiệp vụ đặt vé, tính giá và checkout

**Phạm vi phụ trách.** Bắt đầu từ lúc khách chọn ghế trên web, kết thúc khi Booking trả về mã phiên thanh toán và số tiền đã chốt.

| Chủ đề | Nội dung người trình bày cần liên hệ với mã nguồn |
|---|---|
| Kiến trúc | Trong Booking, route nhận yêu cầu, tầng ứng dụng điều phối giữ ghế và gọi Payment, còn tầng nghiệp vụ tính giá. Lời gọi mở phiên Payment diễn ra sau khi giao dịch giữ ghế đã commit. |
| Mẫu thiết kế | **Strategy** cho phép `Pricing` dùng chung một giao diện tính giá cho ngày thường và cuối tuần. **Facade** cung cấp `CheckoutFacade.start` làm điểm gọi duy nhất cho API checkout gộp. |
| Công nghệ | Pydantic mô tả dữ liệu đặt ghế và các tùy chọn checkout. Python `zoneinfo` xác định ngày chiếu theo múi giờ Việt Nam. [Hợp đồng yêu cầu](../cinema/contracts.py) |
| Kỹ thuật | Dùng `Idempotency-Key`, mã băm SHA-256 của nội dung yêu cầu và `pg_advisory_xact_lock` theo khóa đó để hai lần gửi đồng thời cùng một yêu cầu có thể trả về cùng đơn. |

- **Luồng giao diện.** Khách chọn từ 1 đến 8 ghế. Web gọi `POST /api/holds` để giữ ghế và tạo đơn ở pha `DRAFT`. Khi khách chọn bắp nước, ưu đãi hoặc đổi điểm, `/quote` trả báo giá. Khi khách tiếp tục, `/prepare` chốt các lựa chọn, chuyển sang `READY` và yêu cầu Payment tạo phiên.
- **Strategy cho giá ghế.** `Pricing` chọn `WeekdayPricing` hoặc `WeekendPricing` theo ngày chiếu ở Việt Nam. Với giá gốc 90.000 đồng, một ghế thường và một ghế premium có tổng giá 200.000 đồng ngày thường hoặc 230.000 đồng cuối tuần. Booking dùng giá do máy chủ tính để chốt đơn.
- **Ưu đãi và điểm thành viên.** Máy chủ tra giá combo, điều kiện mã giảm và số điểm khả dụng để tính số tiền cuối cùng. Bước báo giá cho phép thử các lựa chọn. Khi chốt đơn có đổi điểm, Booking khóa dòng tài khoản và ghi giao dịch điểm cùng lần chốt giá, tránh hai đơn đồng thời cùng dùng một số dư.
- **Facade cho API checkout gộp.** Với `POST /api/checkout`, route chỉ gọi `CheckoutFacade.start`. Facade điều phối hai bước giữ ghế và tạo phiên Payment. Đặt đoạn mã này cạnh luồng web nhiều bước ở trên để chỉ rõ điểm vào nào thực sự dùng Facade.
- **Khi khách nhấn lại.** Cùng chủ đơn, cùng nội dung và cùng `Idempotency-Key` cho phép tìm lại đơn đã tạo. Dùng lại khóa với nội dung khác trả 409. Nếu API Payment tạm lỗi sau khi đã giữ ghế qua Facade, gửi lại cùng yêu cầu cho phép tiếp tục từ đơn cũ. Ở luồng web, hai yêu cầu `/prepare` đồng thời với cùng lựa chọn trả về cùng một phiên thanh toán.

**Minh họa.** Lần theo một đơn từ giá ghế ban đầu, báo giá sau khi thêm combo đến số tiền gửi sang Payment. Chỉ ra bước nào khách còn đổi được lựa chọn và bước nào đã chốt giá. [Giao diện đặt vé](../cinema/web/app.js) · [Pricing và các strategy](../cinema/booking/domain.py) · [HoldSeatsUseCase và CheckoutFacade](../cinema/booking/services.py) · [Kiểm thử checkout từng bước](../tests/test_staged_checkout.py)

## Người 4 — Dịch vụ Payment và giao tiếp bất đồng bộ

**Phạm vi phụ trách.** Nhận mã đơn và số tiền từ Booking, giải thích cách Payment tạo phiên, ghi nhận từng lần thử, truyền kết quả và thực hiện yêu cầu hoàn tiền.

| Chủ đề | Nội dung người trình bày cần liên hệ với mã nguồn |
|---|---|
| Kiến trúc | Payment nhận lệnh qua REST, ghi kết quả vào schema `cinema_payment` và chuyển sự kiện qua RabbitMQ. Việc thu tiền và việc Booking nhận kết quả có thể hoàn thành ở hai thời điểm khác nhau. |
| Mẫu thiết kế | **Adapter** chuyển giao diện của bộ xử lý giả lập thành hợp đồng `PaymentGateway`. **Transactional Outbox** là mẫu tích hợp giúp ghi kết quả và sự kiện trong cùng giao dịch. |
| Công nghệ | Python `Protocol` mô tả hợp đồng gateway. PostgreSQL lưu phiên, lần thử, hoàn tiền và outbox. Pika kết nối với RabbitMQ qua AMQP. |
| Kỹ thuật | `SKIP LOCKED` cho phép worker bỏ qua các dòng đang bị khóa. Publisher confirms xác nhận broker đã nhận bản tin. Consumer ACK xác nhận bên nhận đã xử lý xong. Hàng đợi lỗi giữ các bản tin bị từ chối. |

- **Vòng đời thanh toán.** Một phiên đi từ `PENDING` sang `PROCESSING`, rồi `SUCCEEDED` hoặc `DECLINED`. Khi bị từ chối, khách có thể thử lại nếu đơn còn đủ điều kiện. Payment ghi nhận từng lần thử theo khóa yêu cầu để xử lý trường hợp gửi lại.
- **Adapter.** `PaymentService` làm việc qua hợp đồng `PaymentGateway`. Bộ xử lý giả lập trả mã `00` hoặc `05` cùng số biên nhận. `DemoPaymentAdapter` chuyển phản hồi đó thành `ChargeResult` để service quyết định ghi thành công hay từ chối. Cùng adapter cũng chuyển yêu cầu hoàn tiền thành lời gọi `reverse` của bộ xử lý.
- **Transactional Outbox.** Khi thu tiền thành công, Payment ghi trạng thái và sự kiện `payment.succeeded` trong cùng giao dịch PostgreSQL. Worker đọc outbox, gửi qua RabbitMQ rồi đánh dấu đã gửi. Nếu broker tạm dừng, kết quả và sự kiện chờ gửi vẫn tồn tại. Ở chiều ngược lại, Payment tiếp nhận `payment.refund_requested`, đối chiếu mã và số tiền rồi ghi nhận hoàn tiền.

- **Worker và bản tin lỗi.** Worker chọn một bản ghi chờ bằng `FOR UPDATE SKIP LOCKED` để có thể bỏ qua dòng worker khác đang xử lý. Bên gửi dùng xác nhận của RabbitMQ. Bên nhận chỉ ACK sau khi hàm xử lý thành công. Nếu mất kết nối trước ACK, broker có thể giao lại. Bản tin sai định dạng hoặc bị từ chối do sai dữ liệu nghiệp vụ đi vào hàng đợi lỗi (dead-letter queue).

**Minh họa.** Dùng ca kiểm thử dừng broker: Payment đã ở `SUCCEEDED`, sự kiện còn trong outbox và đơn vẫn `HELD`. Khi broker hoạt động lại, Booking nhận kết quả và có thể cấp vé. [PaymentService](../cinema/payment/service.py) · [PaymentGateway và Adapter](../cinema/payment/gateway.py) · [Outbox và RabbitWorker](../cinema/messaging.py) · [Kiểm thử gián đoạn broker](../tests/test_checkout.py)

## Người 5 — Vòng đời đơn, phát hành vé và soát vé

**Phạm vi phụ trách.** Bắt đầu khi Booking nhận kết quả thanh toán. Theo quyết định của Booking tới kết quả cuối cùng của khách và thao tác soát vé tại rạp.

| Chủ đề | Nội dung người trình bày cần liên hệ với mã nguồn |
|---|---|
| Kiến trúc | Booking tiêu thụ sự kiện thanh toán, đối chiếu trạng thái đơn rồi phát hành vé trong giao dịch riêng. Tác vụ đối soát có thể hỏi lại Payment khi kết quả đến chậm. |
| Mẫu thiết kế | **State** chọn hành động theo trạng thái đơn. **Builder** dựng vé cho từng ghế. **Observer** cho phép `BookingObservers` gọi listener ghi log sau khi xác nhận đơn đã commit. |
| Công nghệ | PostgreSQL `LISTEN/NOTIFY` báo thay đổi theo suất cho các tiến trình Booking. FastAPI truyền tín hiệu qua SSE cho `EventSource` trên trình duyệt. Thư viện Python `qrcode` sinh QR dạng SVG từ mã vé. |
| Kỹ thuật | Xử lý lặp theo trạng thái và mã thanh toán để tránh cấp vé hai lần. Khóa dòng vé khi check-in. Khi thanh toán thành công cho đơn đã hết hạn, phát sự kiện yêu cầu hoàn tiền để bù giao dịch. |

- **State.** `BookingService.payment_succeeded` khóa đơn, đối chiếu số tiền rồi chọn hành động theo trạng thái. Đơn `HELD` còn trước hạn xác nhận và còn giữ đủ ghế thì được xác nhận. Đơn hết hạn hoặc đã hủy dẫn đến yêu cầu hoàn tiền. Nếu đơn đã `CONFIRMED` và nhận lại đúng mã thanh toán, Booking bỏ qua bản tin trùng.
- **Kết quả đến chậm.** Trong luồng checkout từng bước, khi khách bắt đầu trả tiền đúng hạn, Booking cho chờ xác nhận thêm tối đa 60 giây sau hạn bắt đầu thanh toán, giới hạn bởi giờ chiếu. Trong khoảng này, tác vụ đối soát có thể hỏi Payment để xác nhận đơn ngay cả khi khách đã đóng trình duyệt. Sau khi quyền giữ ghế thực sự hết hạn, kết quả thành công của đơn cũ dẫn đến hoàn tiền.
- **Builder và Observer.** Khi xác nhận, Booking bán ghế và dùng `TicketBuilder` để tạo một vé cho mỗi ghế trong cùng giao dịch. Bán ghế, xác nhận đơn, tạo vé và cộng điểm cho tài khoản cùng thành công hoặc cùng bị hủy nếu giao dịch lỗi. Khi đơn bị hủy hoặc hết hạn, Booking khôi phục điểm đã dùng. Sau commit, `BookingObservers` gọi listener ghi log. Sơ đồ ghế trên web cập nhật qua đường riêng từ PostgreSQL `NOTIFY`, qua `SeatChangeListener` tới luồng SSE của Booking. Trình duyệt cũng tải lại sơ đồ mỗi 5 giây để bắt kịp thay đổi nếu bỏ lỡ tín hiệu.
- **Tra cứu và soát vé.** QR chứa UUID của vé ứng với một ghế. Nhân viên và quản trị viên có thể tra vé. Khi check-in, Booking kiểm tra phạm vi rạp như phần người 1. Sau khi qua kiểm tra quyền, hai lượt check-in cùng một mã được xử lý lần lượt nhờ khóa dòng vé. Lượt thứ hai nhận `409`.

**Minh họa.** Với đơn thành công, chỉ ra mối liên hệ giữa số ghế, số vé và từng mã QR. Với đơn hết hạn đã nhường ghế cho khách khác, dùng kiểm thử thanh toán muộn để chỉ ba kết quả: đơn cũ có 0 vé, Payment ghi 1 lần hoàn tiền và ghế vẫn thuộc đơn mới. [State, Builder và Observer](../cinema/booking/domain.py) · [Xác nhận đơn và đối soát](../cinema/booking/services.py) · [Listener cập nhật ghế](../cinema/booking/seat_updates.py) · [Kiểm thử hoàn tiền](../tests/test_checkout.py) · [Kiểm thử soát vé](../tests/test_admin.py)
