"""Version 1 API router. Routers are thin: validate, authorise, delegate, serialise."""

from fastapi import APIRouter

from app.api.v1 import meta

api_router = APIRouter()
api_router.include_router(meta.router)
