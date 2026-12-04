from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    auth_email,
    auth_social,
    categories,
    locations,
    maps,
    news,
    products,
    reviews,
    subject,
    subject_applications,
    subjects,
    system,
    tour_routes,
)


api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(auth_email.router)
api_router.include_router(auth_social.router)
api_router.include_router(subject_applications.router)
api_router.include_router(admin.router)
api_router.include_router(subject.router)
api_router.include_router(categories.router)
api_router.include_router(news.router)
api_router.include_router(products.router)
api_router.include_router(locations.router)
api_router.include_router(reviews.router)
api_router.include_router(maps.router)
api_router.include_router(subjects.router)
api_router.include_router(tour_routes.router)
