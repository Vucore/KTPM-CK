# Người 3 — Từ giữ ghế đến chốt giá thanh toán

**Câu mở đầu:** “Khách giữ A5 trước, có thể đổi combo hoặc áp mã trong lúc chọn, rồi mới chốt số tiền để thanh toán.”

## Kiến trúc và luồng thực tế

Booking tách **route FastAPI** nhận yêu cầu, **use case** điều phối đặt vé và **lớp nghiệp vụ** tính giá. Trên web có ba bước:

1. **Giữ ghế** — `/api/holds` tạo đơn `DRAFT`, ghi hạn giữ và giữ ghế trong cùng giao dịch PostgreSQL. Nhờ vậy khách có thời gian chọn thêm dịch vụ. [booking/api.py:282](../cinema/booking/api.py#L282) · [booking/services.py:276](../cinema/booking/services.py#L276)
2. **Báo giá** — `/quote` tính lại tiền theo combo, ưu đãi và điểm. Với `commit=False`, Booking trả giá dự kiến để khách còn đổi lựa chọn. [booking/api.py:288](../cinema/booking/api.py#L288) · [booking/services.py:398](../cinema/booking/services.py#L398)
3. **Chốt giá** — `/prepare` kiểm tra chủ đơn và hạn giữ, lưu số tiền ở pha `READY`, sau đó gọi Payment để mở phiên với đúng số tiền đó. [booking/services.py:379](../cinema/booking/services.py#L379) · [booking/services.py:404](../cinema/booking/services.py#L404) · [booking/api.py:292](../cinema/booking/api.py#L292)

## Mẫu thiết kế và trường hợp nhấn hai lần

| Mẫu hoặc kỹ thuật | Vì sao dùng ở đây? | Mở mã nguồn |
|---|---|---|
| **Strategy** | `Pricing.total` chọn chính sách ngày thường hoặc cuối tuần theo giờ Việt Nam. Nhờ tách chính sách khỏi luồng giữ ghế, cùng một ghế thường giá gốc 90.000 đồng có thể tính thành 105.000 đồng cuối tuần. | [booking/domain.py:39](../cinema/booking/domain.py#L39) · [booking/domain.py:50](../cinema/booking/domain.py#L50) |
| **Facade** | API gộp `POST /api/checkout` chỉ cần gọi `CheckoutFacade.start`. Facade biết phải giữ ghế trước rồi mới tạo phiên Payment. Luồng web ba bước ở trên cho phép khách sửa lựa chọn giữa hai thao tác này. | [booking/api.py:295](../cinema/booking/api.py#L295) · [booking/services.py:436](../cinema/booking/services.py#L436) |
| **Chống xử lý lặp** | Khi giữ ghế, Booking khóa theo `Idempotency-Key` và so mã băm nội dung: cùng yêu cầu nhận lại đơn cũ, đổi nội dung nhận **409**. Khi chốt hai lần với cùng lựa chọn, Payment dùng mã đơn duy nhất để trả cùng phiên. | [booking/services.py:239](../cinema/booking/services.py#L239) · [booking/services.py:422](../cinema/booking/services.py#L422) · [payment/repository.py:9](../cinema/payment/repository.py#L9) |
