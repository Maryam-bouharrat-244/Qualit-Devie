from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings

app = FastAPI(title="Quality Life API", version="0.1.0")
app.add_middleware(
	CORSMiddleware,
	allow_origins=get_settings().allowed_cors_origins,
	allow_credentials=False,
	allow_methods=["GET", "POST"],
	allow_headers=["Content-Type", "Authorization"],
)
app.include_router(api_router)