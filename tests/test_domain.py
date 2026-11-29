from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from cinema.booking.domain import (
    STATES,
    BookingConfirmed,
    BookingObservers,
    CancelledState,
    CheckInRejected,
    CheckInWindow,
    ConfirmedState,
    ExpiredState,
    HeldState,
    Pricing,
    SeatMapObserver,
    TicketBuilder,
    WeekdayPricing,
    WeekendPricing,
    calculate_discount,
    member_tier,
    ticket_state,
)
from cinema.contracts import AdminBlogPostInput, AdminMovieInput, AdminPromotionInput
from cinema.payment.gateway import DemoPaymentAdapter, DemoProcessor


def test_pricing_uses_local_day_and_seat_type():
    pricing = Pricing(WeekdayPricing(), WeekendPricing())
    seats = [{"seat_type": "STANDARD"}, {"seat_type": "PREMIUM"}]
    friday_at_six_pm_utc = datetime(2026, 11, 20, 18, tzinfo=UTC)
    assert pricing.total(friday_at_six_pm_utc, 90000, seats) == 230000
    assert pricing.total(friday_at_six_pm_utc - timedelta(days=1), 90000, seats) == 200000

    couple_seats = [{"seat_type": "COUPLE"}]
    assert pricing.total(friday_at_six_pm_utc - timedelta(days=1), 90000, couple_seats) == 195000
    assert pricing.total(friday_at_six_pm_utc, 90000, couple_seats) == 225000


class RecordingSettlement:
    def __init__(self):
        self.calls = []

    def confirm(self):
        self.calls.append("confirm")

    def expire(self):
        self.calls.append("expire")

    def refund(self):
        self.calls.append("refund")


def run_payment(state, booking, payment_id, now):
    settlement = RecordingSettlement()
    next_state = state.on_payment(booking, payment_id, now, settlement)
    return next_state, settlement.calls


def test_state_payment_on_time_confirms_booking():
    expiry = datetime.now(UTC)
    booking = {"expires_at": expiry}
    assert run_payment(HeldState(), booking, uuid4(), expiry - timedelta(seconds=1)) == (
        "CONFIRMED",
        ["confirm"],
    )


def test_state_late_payment_at_exact_deadline_expires_and_refunds():
    expiry = datetime.now(UTC)
    booking = {"expires_at": expiry}
    assert run_payment(HeldState(), booking, uuid4(), expiry) == ("EXPIRED", ["expire", "refund"])


def test_state_duplicate_delivery_of_same_payment_is_ignored():
    payment = uuid4()
    booking = {"payment_id": payment}
    assert run_payment(ConfirmedState(), booking, payment, datetime.now(UTC)) == ("CONFIRMED", [])


def test_state_second_payment_for_confirmed_booking_is_refunded_without_touching_booking():
    booking = {"payment_id": uuid4()}
    # Chỉ hoàn khoản thứ hai: không expire, không hoàn điểm, đơn vẫn CONFIRMED.
    assert run_payment(ConfirmedState(), booking, uuid4(), datetime.now(UTC)) == ("CONFIRMED", ["refund"])


@pytest.mark.parametrize("state", [ExpiredState(), CancelledState()])
def test_state_payment_for_closed_booking_is_refunded(state):
    assert run_payment(state, {}, uuid4(), datetime.now(UTC)) == (state.name, ["refund"])


def test_states_registry_covers_every_booking_status():
    assert set(STATES) == {"HELD", "CONFIRMED", "EXPIRED", "CANCELLED"}
    assert all(name == state.name for name, state in STATES.items())


def test_ticket_state_check_in_window():
    starts_at = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)  # 20:00 giờ Việt Nam
    window = CheckInWindow(timedelta(minutes=30), timedelta(minutes=30))
    ticket = {"starts_at": starts_at, "checked_in_at": None}
    issued = ticket_state(ticket)
    assert issued.name == "ISSUED"

    with pytest.raises(CheckInRejected, match="Chưa đến giờ soát vé.*19:30 01/12/2026"):
        issued.check_in(ticket, starts_at - timedelta(minutes=31), window)
    assert issued.check_in(ticket, starts_at - timedelta(minutes=30), window) == "CHECKED_IN"
    assert issued.check_in(ticket, starts_at + timedelta(minutes=30), window) == "CHECKED_IN"
    with pytest.raises(CheckInRejected, match="Đã quá giờ vào rạp"):
        issued.check_in(ticket, starts_at + timedelta(minutes=31), window)


def test_checked_in_ticket_cannot_be_checked_in_again():
    ticket = {"starts_at": datetime.now(UTC), "checked_in_at": datetime.now(UTC)}
    state = ticket_state(ticket)
    assert state.name == "CHECKED_IN"
    with pytest.raises(CheckInRejected, match="đã được soát"):
        state.check_in(ticket, datetime.now(UTC), CheckInWindow())


def test_builder_and_independent_observers():
    booking_id = uuid4()
    ticket = TicketBuilder(booking_id, "screening", "A5").for_customer("Minh").build()
    assert ticket["booking_id"] == booking_id
    assert ticket["customer_name"] == "Minh"
    assert TicketBuilder(booking_id, "screening", "A6").build()["customer_name"] is None

    seat_updates = SeatMapObserver()
    events = []
    event = BookingConfirmed(booking_id, "screening", 2)
    BookingObservers([seat_updates, events.append]).notify(event)
    assert seat_updates.revision("screening") == 1
    assert events == [event]


def test_adapter_maps_provider_codes():
    gateway = DemoPaymentAdapter(DemoProcessor())
    payment, attempt = uuid4(), uuid4()
    approved = gateway.charge(payment, attempt, 90000, "success")
    declined = gateway.charge(payment, attempt, 90000, "decline")
    assert approved.approved
    assert not declined.approved
    assert gateway.refund(payment, approved.reference, 90000).startswith("REFUND-")


def test_calculate_discount_and_member_tiers():
    promo_percent = {"discount_type": "PERCENT", "discount_value": 20, "min_amount": 100000}
    discount, used = calculate_discount(200000, promo_percent, 10, 50)
    assert discount == 50000
    assert used == 10

    promo_fixed = {"discount_type": "FIXED", "discount_value": 25000, "min_amount": 75000}
    assert calculate_discount(100000, promo_fixed, 0, 0) == (25000, 0)

    # Cap ensures final payable amount remains >= 10,000 VND
    assert calculate_discount(80000, promo_fixed, 100, 100) == (70000, 45)

    with pytest.raises(ValueError):
        calculate_discount(50000, promo_fixed, 0, 0)
    with pytest.raises(ValueError):
        calculate_discount(100000, None, 10, 5)

    assert member_tier(0)["name"] == "Member"
    assert member_tier(1_500_000)["name"] == "D-Star"
    assert member_tier(4_000_000)["name"] == "X-Star"


def test_admin_contract_validators():
    promo = AdminPromotionInput(
        id="promo-test",
        title="Ưu đãi thử nghiệm",
        tag="Test",
        summary="Giảm 20k",
        code="  dut20test ",
    )
    assert promo.code == "DUT20TEST"

    info_promo = AdminPromotionInput(
        id="promo-info",
        title="Tin tức",
        tag="Info",
        summary="Không mã",
        code="   ",
        discount_type="INFO",
    )
    assert info_promo.code is None

    blog = AdminBlogPostInput(
        id="blog-test",
        title="Bài viết mới",
        summary="Tóm tắt",
        content="Nội dung",
        movie_id="  ",
    )
    assert blog.movie_id is None

    movie = AdminMovieInput(
        id="new-film",
        title="Phim Mới",
        genre="Hành động",
        duration_minutes=120,
        synopsis="Nội dung phim mới",
        age_rating="T16",
    )
    assert movie.id == "new-film"

