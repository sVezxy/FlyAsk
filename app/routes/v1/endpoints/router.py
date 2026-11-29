from fastapi import APIRouter

from app.routes.v1.endpoints import airports, flights, rules, services, transport, weather

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(airports.router)
api_router.include_router(flights.router)
api_router.include_router(rules.router)
api_router.include_router(services.router)
api_router.include_router(transport.router)
api_router.include_router(weather.router)
