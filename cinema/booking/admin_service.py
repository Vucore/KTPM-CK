

class AdminService:
    """Coordinates admin and staff operations across Booking and Catalog."""

    def __init__(self, bookings, auth, catalog, booking_service):
        self.bookings = bookings
        self.auth = auth
        self.catalog = catalog
        self.booking_service = booking_service

    def overview(self):
        return self.booking_service.admin_overview()

    def list_bookings(self, status=None, query=None):
        return self.booking_service.admin_bookings(status, query)

    def check_in(self, code, staff_id):
        return self.booking_service.check_in_ticket(code, staff_id)

    def ensure_screening_deletable(self, screening_id):
        return self.booking_service.ensure_screening_deletable(screening_id)

    def update_role(self, actor_id, account_id, role):
        return self.auth.update_role(actor_id, account_id, role)

