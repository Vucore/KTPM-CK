from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Lock
from typing import Protocol
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

LOGGER = logging.getLogger(__name__)
LOCAL_TIME = ZoneInfo("Asia/Ho_Chi_Minh")
MIN_PAYABLE_AMOUNT = 10000
POINT_VALUE_VND = 1000


class PricingStrategy:
    def price(self, base_price: int, seats: list[dict]) -> int:
        total = 0
        standard = self.standard_price(base_price)
        for seat in seats:
            seat_type = seat["seat_type"]
            if seat_type == "COUPLE":
                total += standard * 2 + 15000
            elif seat_type == "PREMIUM":
                total += standard + 20000
            else:
                total += standard
        return total

    def standard_price(self, base_price: int) -> int:
        raise NotImplementedError


class WeekdayPricing(PricingStrategy):
    def standard_price(self, base_price: int) -> int:
        return base_price


class WeekendPricing(PricingStrategy):
    def standard_price(self, base_price: int) -> int:
        return base_price + 15000


class Pricing:
    def __init__(self, weekday: PricingStrategy, weekend: PricingStrategy):
        self.weekday = weekday
        self.weekend = weekend

    def total(self, starts_at: datetime, base_price: int, seats: list[dict]):
        strategy = self.weekend if starts_at.astimezone(LOCAL_TIME).weekday() >= 5 else self.weekday
        return strategy.price(base_price, seats)


def member_tier(total_spent: int) -> dict:
    if total_spent >= 4_000_000:
        return {"name": "X-Star", "next_tier": None, "remaining": 0, "progress": 100}
    if total_spent >= 1_500_000:
        remaining = 4_000_000 - total_spent
        progress = int((total_spent - 1_500_000) * 100 / 2_500_000)
        return {"name": "D-Star", "next_tier": "X-Star", "remaining": remaining, "progress": progress}
    remaining = 1_500_000 - total_spent
    progress = int(total_spent * 100 / 1_500_000)
    return {"name": "Member", "next_tier": "D-Star", "remaining": remaining, "progress": progress}


def calculate_discount(
    subtotal: int,
    promo: dict | None,
    redeem_points: int,
    available_points: int,
) -> tuple[int, int]:
    discount = 0
    if promo:
        if subtotal < promo["min_amount"]:
            raise ValueError(f"Mã ưu đãi áp dụng cho đơn từ {promo['min_amount']:,} ₫.".replace(",", "."))
        if promo["discount_type"] == "PERCENT":
            discount += (subtotal * promo["discount_value"]) // 100
        elif promo["discount_type"] == "FIXED":
            discount += promo["discount_value"]

    points_used = 0
    if redeem_points > 0:
        if redeem_points > available_points:
            raise ValueError("Số điểm D-Star hiện tại không đủ để quy đổi.")
        useful_points = max(0, subtotal - MIN_PAYABLE_AMOUNT - discount) // POINT_VALUE_VND
        points_used = min(redeem_points, useful_points)
        discount += points_used * POINT_VALUE_VND

    max_discount = max(0, subtotal - MIN_PAYABLE_AMOUNT)
    discount = min(discount, max_discount)
    return discount, points_used


class CheckoutPricing:
    """Pure checkout calculation; catalog data and point balance are supplied by the caller."""

    def total(self, seat_amount: int, items: tuple, redeem_points: int, available_points: int) -> dict:
        concessions, concessions_amount, promo, promo_code = items
        subtotal = seat_amount + concessions_amount
        discount, points_used = calculate_discount(subtotal, promo, redeem_points, available_points)
        return {
            "concessions": concessions,
            "concessions_amount": concessions_amount,
            "discount_amount": discount,
            "promo_code": promo_code,
            "points_redeemed": points_used,
            "amount": subtotal - discount,
        }


# ---------------------------------------------------------------------------
# State: vòng đời đơn đặt vé khi nhận sự kiện payment.succeeded
# ---------------------------------------------------------------------------


class PaymentSettlement(Protocol):
    """Context mà các BookingState điều khiển. BookingService cài đặt các thao tác DB."""

    def confirm(self) -> None:
        """Bán ghế, phát hành vé cho từng ghế và cộng điểm thành viên."""

    def expire(self) -> None:
        """Nhả ghế đang giữ, chuyển đơn sang EXPIRED và hoàn điểm đã dùng."""

    def refund(self) -> None:
        """Yêu cầu Payment hoàn lại khoản thanh toán vừa nhận."""


class BookingState:
    name: str

    def on_payment(
        self, booking: dict, payment_id: UUID, now: datetime, settlement: PaymentSettlement
    ) -> str:
        """Xử lý một khoản thanh toán thành công và trả về trạng thái kế tiếp của đơn."""
        raise NotImplementedError


class HeldState(BookingState):
    name = "HELD"

    def on_payment(self, booking, payment_id, now, settlement):
        if now < booking["expires_at"]:
            # Thanh toán đúng hạn: giữ ghế thành bán ghế.
            settlement.confirm()
            return ConfirmedState.name
        # Thanh toán đến muộn: ghế phải được nhả và tiền phải được trả lại.
        settlement.expire()
        settlement.refund()
        return ExpiredState.name


class ConfirmedState(BookingState):
    name = "CONFIRMED"

    def on_payment(self, booking, payment_id, now, settlement):
        if booking["payment_id"] != payment_id:
            # Một khoản thanh toán thứ hai cho đơn đã bán: chỉ hoàn khoản đó, đơn giữ nguyên.
            settlement.refund()
        # Cùng payment được gửi lại (RabbitMQ giao trùng): bỏ qua.
        return self.name


class ExpiredState(BookingState):
    name = "EXPIRED"

    def on_payment(self, booking, payment_id, now, settlement):
        settlement.refund()
        return self.name


class CancelledState(BookingState):
    name = "CANCELLED"

    def on_payment(self, booking, payment_id, now, settlement):
        settlement.refund()
        return self.name


STATES: dict[str, BookingState] = {
    state.name: state for state in (HeldState(), ConfirmedState(), ExpiredState(), CancelledState())
}


# ---------------------------------------------------------------------------
# State: vòng đời vé khi soát vé tại rạp (ISSUED -> CHECKED_IN)
# ---------------------------------------------------------------------------


class CheckInRejected(ValueError):
    pass


@dataclass(frozen=True)
class CheckInWindow:
    """Khung giờ soát vé tính theo giờ chiếu của suất."""

    opens_before: timedelta = timedelta(minutes=30)
    closes_after: timedelta = timedelta(minutes=30)

    def opens_at(self, starts_at: datetime) -> datetime:
        return starts_at - self.opens_before

    def closes_at(self, starts_at: datetime) -> datetime:
        return starts_at + self.closes_after


def _local(moment: datetime) -> str:
    return moment.astimezone(LOCAL_TIME).strftime("%H:%M %d/%m/%Y")


class TicketState:
    name: str

    def check_in(self, ticket: dict, now: datetime, window: CheckInWindow) -> str:
        """Kiểm tra vé có được vào rạp không và trả về trạng thái kế tiếp của vé."""
        raise NotImplementedError


class IssuedTicketState(TicketState):
    name = "ISSUED"

    def check_in(self, ticket, now, window):
        starts_at = ticket["starts_at"]
        if now < window.opens_at(starts_at):
            raise CheckInRejected(
                f"Chưa đến giờ soát vé. Suất chiếu lúc {_local(starts_at)}, "
                f"mở soát vé từ {_local(window.opens_at(starts_at))}."
            )
        if now > window.closes_at(starts_at):
            raise CheckInRejected(
                f"Đã quá giờ vào rạp của suất {_local(starts_at)}. Vé không còn hiệu lực soát vé."
            )
        return CheckedInTicketState.name


class CheckedInTicketState(TicketState):
    name = "CHECKED_IN"

    def check_in(self, ticket, now, window):
        raise CheckInRejected("Vé này đã được soát vào rạp trước đó.")


TICKET_STATES: dict[str, TicketState] = {
    state.name: state for state in (IssuedTicketState(), CheckedInTicketState())
}


def ticket_state(ticket: dict) -> TicketState:
    return TICKET_STATES[CheckedInTicketState.name if ticket["checked_in_at"] else IssuedTicketState.name]


class TicketBuilder:
    def __init__(self, booking_id: UUID, screening_id: str, seat: str):
        self.booking_id = booking_id
        self.screening_id = screening_id
        self.seat = seat
        self.customer_name = None

    def for_customer(self, name: str | None) -> TicketBuilder:
        self.customer_name = name
        return self

    def build(self):
        return {
            "code": uuid4(),
            "booking_id": self.booking_id,
            "screening_id": self.screening_id,
            "seat": self.seat,
            "customer_name": self.customer_name,
        }


@dataclass(frozen=True)
class BookingConfirmed:
    booking_id: UUID
    screening_id: str
    seat_count: int


class BookingObservers:
    def __init__(self, listeners):
        self.listeners = tuple(listeners)

    def notify(self, event: BookingConfirmed):
        for listener in self.listeners:
            try:
                listener(event)
            except Exception:
                LOGGER.exception("Booking observer failed after commit")


class SeatMapObserver:
    def __init__(self):
        self.versions: dict[str, int] = {}
        self.lock = Lock()

    def __call__(self, event: BookingConfirmed):
        self.changed(event.screening_id)

    def changed(self, screening_id: str):
        with self.lock:
            self.versions[screening_id] = self.versions.get(screening_id, 0) + 1

    def revision(self, screening_id: str):
        with self.lock:
            return self.versions.get(screening_id, 0)


def log_confirmation(event: BookingConfirmed):
    logging.getLogger("uvicorn.error.cinema").info(
        "booking_confirmed screening=%s seats=%s",
        event.screening_id,
        event.seat_count,
    )
