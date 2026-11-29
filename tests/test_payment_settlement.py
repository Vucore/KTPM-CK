"""BookingService.payment_succeeded với repository giả: kiểm tra State điều khiển đúng thao tác."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

from cinema.booking.domain import BookingObservers
from cinema.booking.services import BookingService
from cinema.contracts import PaymentEvent

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


class FakeConnection:
    def __init__(self, log):
        self.log = log

    def execute(self, query, *args):
        return SimpleNamespace(fetchone=lambda: {"now": NOW})


class FakeDatabase:
    def __init__(self, log):
        self.log = log

    @contextmanager
    def transaction(self):
        yield FakeConnection(self.log)
        self.log.append("commit")


class Recorder:
    """Ghi lại mọi lời gọi repository theo thứ tự."""

    def __init__(self, log, prefix, returns=None):
        self.log, self.prefix, self.returns = log, prefix, returns or {}

    def __getattr__(self, name):
        def call(connection, *args):
            self.log.append(f"{self.prefix}.{name}")
            return self.returns.get(name)

        return call


def make_service(booking):
    log, tickets, events = [], [], []
    bookings = Recorder(log, "bookings", {"lock": booking})
    seats = Recorder(log, "seats", {"sell": len(booking["seats"])})
    accounts = Recorder(log, "accounts")
    outbox = Recorder(log, "outbox")
    ticket_repo = Recorder(log, "tickets")
    ticket_repo.insert = lambda connection, ticket: tickets.append(ticket)

    def observer(event):
        log.append("observer")
        events.append(event)

    service = BookingService(
        FakeDatabase(log), bookings, seats, ticket_repo, outbox, BookingObservers([observer]), accounts
    )
    return service, log, tickets, events


def booking_row(status, **overrides):
    return {
        "id": uuid4(),
        "status": status,
        "amount": 200000,
        "screening_id": "scr-1",
        "seats": ["A1", "A2", "A3"],
        "customer_name": "Minh",
        "expires_at": NOW + timedelta(minutes=1),
        "payment_id": None,
        "account_id": uuid4(),
        "points_redeemed": 20,
        "movie_title": "Sài Gòn Sau Mưa",
        **overrides,
    }


def event_for(booking, payment_id=None):
    return PaymentEvent(payment_id=payment_id or uuid4(), booking_id=booking["id"], amount=booking["amount"])


def test_on_time_payment_issues_one_ticket_per_seat_and_notifies_after_commit():
    booking = booking_row("HELD")
    service, log, tickets, events = make_service(booking)

    service.payment_succeeded(event_for(booking))

    assert [ticket["seat"] for ticket in tickets] == ["A1", "A2", "A3"]
    assert len({ticket["code"] for ticket in tickets}) == 3
    assert all(ticket["customer_name"] == "Minh" for ticket in tickets)
    assert "bookings.confirm" in log and "accounts.add_spent_and_earn" in log
    assert log.index("commit") < log.index("observer")
    assert events[0].seat_count == 3


def test_late_payment_releases_seats_restores_points_and_requests_refund():
    booking = booking_row("HELD", expires_at=NOW)
    service, log, tickets, events = make_service(booking)

    service.payment_succeeded(event_for(booking))

    assert tickets == [] and events == []
    assert log.count("accounts.record_point_transaction") == 1
    assert {"seats.release", "bookings.expire", "outbox.add"} <= set(log)
    assert "bookings.confirm" not in log


def test_second_payment_for_confirmed_booking_refunds_without_restoring_points():
    booking = booking_row("CONFIRMED", payment_id=uuid4())
    service, log, tickets, events = make_service(booking)

    service.payment_succeeded(event_for(booking))

    assert "outbox.add" in log
    assert "accounts.record_point_transaction" not in log
    assert tickets == [] and events == []


def test_redelivered_payment_changes_nothing():
    payment_id = uuid4()
    booking = booking_row("CONFIRMED", payment_id=payment_id)
    service, log, tickets, events = make_service(booking)

    service.payment_succeeded(event_for(booking, payment_id))

    assert log == ["bookings.lock", "commit"]
    assert tickets == [] and events == []
