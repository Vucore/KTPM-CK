from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from cinema.booking.admin_service import AdminService
from cinema.contracts import (
    AdminAuditoriumInput,
    AdminBlogPostInput,
    AdminCinemaInput,
    AdminConcessionInput,
    AdminMovieInput,
    AdminPromotionInput,
    AdminRoleUpdate,
    AdminScreeningInput,
)


def create_admin_router(admin_service: AdminService, admin_account, staff_account, same_origin):
    router = APIRouter(prefix="/api/admin")
    Admin = Annotated[dict, Depends(admin_account)]
    Staff = Annotated[dict, Depends(staff_account)]

    @router.get("/overview")
    def overview(admin: Admin):
        return admin_service.overview()

    @router.get("/bookings")
    def bookings(staff: Staff, status: str | None = None, q: str | None = None):
        return admin_service.list_bookings(status, q)

    @router.post("/tickets/{code}/check-in", dependencies=same_origin)
    def check_in(code: UUID, staff: Staff):
        return admin_service.check_in(code, staff["id"])

    @router.get("/catalog")
    def catalog_snapshot(admin: Admin):
        return admin_service.catalog_snapshot()

    @router.post("/movies", status_code=201, dependencies=same_origin)
    def create_movie(payload: AdminMovieInput, admin: Admin):
        return admin_service.save_movie(payload)

    @router.put("/movies/{movie_id}", dependencies=same_origin)
    def update_movie(movie_id: str, payload: AdminMovieInput, admin: Admin):
        return admin_service.save_movie(payload, movie_id)

    @router.delete("/movies/{movie_id}", status_code=204, dependencies=same_origin)
    def delete_movie(movie_id: str, admin: Admin):
        admin_service.delete_movie(movie_id)

    @router.post("/cinemas", status_code=201, dependencies=same_origin)
    def create_cinema(payload: AdminCinemaInput, admin: Admin):
        return admin_service.save_cinema(payload)

    @router.put("/cinemas/{cinema_id}", dependencies=same_origin)
    def update_cinema(cinema_id: str, payload: AdminCinemaInput, admin: Admin):
        return admin_service.save_cinema(payload, cinema_id)

    @router.post("/auditoriums", status_code=201, dependencies=same_origin)
    def create_auditorium(payload: AdminAuditoriumInput, admin: Admin):
        return admin_service.save_auditorium(payload)

    @router.post("/screenings", status_code=201, dependencies=same_origin)
    def create_screening(payload: AdminScreeningInput, admin: Admin):
        return admin_service.save_screening(payload)

    @router.put("/screenings/{screening_id}", dependencies=same_origin)
    def update_screening(screening_id: str, payload: AdminScreeningInput, admin: Admin):
        return admin_service.save_screening(payload, screening_id)

    @router.delete("/screenings/{screening_id}", status_code=204, dependencies=same_origin)
    def delete_screening(screening_id: str, admin: Admin):
        admin_service.delete_screening(screening_id)

    @router.post("/concessions", status_code=201, dependencies=same_origin)
    def create_concession(payload: AdminConcessionInput, admin: Admin):
        return admin_service.save_concession(payload)

    @router.put("/concessions/{concession_id}", dependencies=same_origin)
    def update_concession(concession_id: str, payload: AdminConcessionInput, admin: Admin):
        return admin_service.save_concession(payload, concession_id)

    @router.delete("/concessions/{concession_id}", status_code=204, dependencies=same_origin)
    def delete_concession(concession_id: str, admin: Admin):
        admin_service.delete_concession(concession_id)

    @router.post("/promotions", status_code=201, dependencies=same_origin)
    def create_promotion(payload: AdminPromotionInput, admin: Admin):
        return admin_service.save_promotion(payload)

    @router.put("/promotions/{promotion_id}", dependencies=same_origin)
    def update_promotion(promotion_id: str, payload: AdminPromotionInput, admin: Admin):
        return admin_service.save_promotion(payload, promotion_id)

    @router.delete("/promotions/{promotion_id}", status_code=204, dependencies=same_origin)
    def delete_promotion(promotion_id: str, admin: Admin):
        admin_service.delete_promotion(promotion_id)

    @router.post("/blog-posts", status_code=201, dependencies=same_origin)
    def create_blog_post(payload: AdminBlogPostInput, admin: Admin):
        return admin_service.save_blog_post(payload)

    @router.put("/blog-posts/{post_id}", dependencies=same_origin)
    def update_blog_post(post_id: str, payload: AdminBlogPostInput, admin: Admin):
        return admin_service.save_blog_post(payload, post_id)

    @router.delete("/blog-posts/{post_id}", status_code=204, dependencies=same_origin)
    def delete_blog_post(post_id: str, admin: Admin):
        admin_service.delete_blog_post(post_id)

    @router.get("/accounts")
    def accounts(admin: Admin):
        return admin_service.list_accounts()

    @router.patch("/accounts/{account_id}/role", dependencies=same_origin)
    def update_role(account_id: UUID, payload: AdminRoleUpdate, admin: Admin):
        return admin_service.update_role(admin["id"], account_id, payload.role)

    return router
