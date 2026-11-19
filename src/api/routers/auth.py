from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from src.auth.security import verify_token
from src.auth.store import AuthStore, User

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterBody(BaseModel):
    email: str
    password: str = Field(min_length=6)
    display_name: str = ""


class LoginBody(BaseModel):
    email: str
    password: str


async def get_current_user(authorization: str | None = Header(default=None)) -> User:
    """FastAPI dependency: requires `Authorization: Bearer <token>`."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="احراز هویت لازم است")

    token = authorization.removeprefix("Bearer ").strip()
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="نشست منقضی شده یا نامعتبر است")

    user = await AuthStore().get_by_id(payload["uid"])
    if user is None:
        raise HTTPException(status_code=401, detail="کاربر یافت نشد")
    return user


@router.post("/register")
async def register(body: RegisterBody):
    store = AuthStore()
    user, error = await store.register(body.email, body.password, body.display_name)
    if error:
        raise HTTPException(status_code=400, detail=error)
    token, _ = await store.login(body.email, body.password)
    return {"token": token, "user": {"id": user.id, "email": user.email, "display_name": user.display_name}}


@router.post("/login")
async def login(body: LoginBody):
    store = AuthStore()
    token, error = await store.login(body.email, body.password)
    if error:
        raise HTTPException(status_code=401, detail=error)
    payload = verify_token(token)
    user = await store.get_by_id(payload["uid"])
    return {"token": token, "user": {"id": user.id, "email": user.email, "display_name": user.display_name}}


@router.get("/me")
async def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "display_name": user.display_name}
