"""Version 1 API router. Routers are thin: validate, authorise, delegate, serialise."""

from fastapi import APIRouter

from app.api.v1 import auth, facilities, inventory, medicines, meta

api_router = APIRouter()
api_router.include_router(meta.router)
api_router.include_router(auth.router)
api_router.include_router(facilities.router)
api_router.include_router(medicines.router)
api_router.include_router(inventory.router)
