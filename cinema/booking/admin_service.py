from uuid import UUID

from cinema.booking.auth import AuthService
from cinema.booking.services import BookingService, CatalogClient
from cinema.contracts import (
    AdminAuditoriumInput,
    AdminBlogPostInput,
    AdminCinemaInput,
    AdminConcessionInput,
    AdminMovieInput,
    AdminPromotionInput,
    AdminScreeningInput,
)


class AdminService:
    """Coordinates admin and staff operations across Booking and Catalog."""

    def __init__(self, auth: AuthService, catalog: CatalogClient, booking_service: BookingService):
        self.auth = auth
        self.catalog = catalog
        self.booking_service = booking_service

    def overview(self):
        return self.booking_service.admin_overview()

    def list_bookings(self, status: str | None = None, query: str | None = None):
        return self.booking_service.admin_bookings(status, query)

    def check_in(self, code: UUID, staff_id: UUID):
        return self.booking_service.check_in_ticket(code, staff_id)

    def delete_screening(self, screening_id: str):
        self.booking_service.ensure_screening_deletable(screening_id)
        return self.catalog.delete_screening(screening_id)

    def update_role(self, actor_id: UUID, account_id: UUID, role: str):
        return self.auth.update_role(actor_id, account_id, role)

    def catalog_snapshot(self):
        return self.catalog.admin_snapshot()

    def list_accounts(self):
        return self.auth.list_accounts()

    def save_movie(self, payload: AdminMovieInput, movie_id: str | None = None):
        return self.catalog.save_movie(payload, movie_id)

    def delete_movie(self, movie_id: str):
        return self.catalog.delete_movie(movie_id)

    def save_cinema(self, payload: AdminCinemaInput, cinema_id: str | None = None):
        return self.catalog.save_cinema(payload, cinema_id)

    def save_auditorium(self, payload: AdminAuditoriumInput):
        return self.catalog.save_auditorium(payload)

    def save_screening(self, payload: AdminScreeningInput, screening_id: str | None = None):
        return self.catalog.save_screening(payload, screening_id)

    def save_concession(self, payload: AdminConcessionInput, concession_id: str | None = None):
        return self.catalog.save_concession(payload, concession_id)

    def delete_concession(self, concession_id: str):
        return self.catalog.delete_concession(concession_id)

    def save_promotion(self, payload: AdminPromotionInput, promotion_id: str | None = None):
        return self.catalog.save_promotion(payload, promotion_id)

    def delete_promotion(self, promotion_id: str):
        return self.catalog.delete_promotion(promotion_id)

    def save_blog_post(self, payload: AdminBlogPostInput, blog_post_id: str | None = None):
        return self.catalog.save_blog_post(payload, blog_post_id)

    def delete_blog_post(self, blog_post_id: str):
        return self.catalog.delete_blog_post(blog_post_id)
