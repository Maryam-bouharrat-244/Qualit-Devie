from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.api.dependencies import get_auth_service, get_current_actor, get_bearer_token
from app.services.auth.service import AuthService, AuthenticatedActor, AuthenticationError, LoginRateLimitError, RegistrationError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class CredentialsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    role: str


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: CredentialsRequest, service: Annotated[AuthService, Depends(get_auth_service)]) -> AuthResponse:
    try:
        actor, token = await service.register(str(payload.email), payload.password)
    except RegistrationError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return AuthResponse(access_token=token, email=actor.email, role=actor.role)


@router.post("/login", response_model=AuthResponse)
async def login(payload: CredentialsRequest, service: Annotated[AuthService, Depends(get_auth_service)]) -> AuthResponse:
    try:
        actor, token = await service.login(str(payload.email), payload.password)
    except LoginRateLimitError as error:
        raise HTTPException(status_code=429, detail="Too many failed attempts, try again later") from error
    except AuthenticationError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    return AuthResponse(access_token=token, email=actor.email, role=actor.role)


@router.get("/me")
async def me(actor: Annotated[AuthenticatedActor, Depends(get_current_actor)]) -> dict[str, str]:
    return {"email": actor.email, "role": actor.role}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    token: Annotated[str, Depends(get_bearer_token)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> None:
    await service.revoke(token)