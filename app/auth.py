from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlmodel import Session, select

from app.db import get_session
from app.models import User
from app.profile import CITIES, Profile
from app.security import create_token, hash_password, read_token, verify_password

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)


class SignupRequest(Profile):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    token: str


def apply_profile(user: User, profile: Profile):
    user.diet = profile.diet
    user.allergens = profile.allergens
    user.city = profile.city
    user.address = profile.address
    user.budget = profile.budget
    user.lat, user.lng = CITIES[profile.city]


def save_new_user(session: Session, email: str, profile: Profile, password_hash=None):
    user = User(email=email, password_hash=password_hash)
    apply_profile(user, profile)
    session.add(user)
    session.commit()
    return user


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> User:
    user_id = read_token(credentials.credentials) if credentials else None
    user = session.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status_code=401, detail="Please log in")
    return user


@router.post("/auth/signup", response_model=TokenResponse, status_code=201)
def signup(body: SignupRequest, session: Session = Depends(get_session)):
    email = body.email.lower()
    if session.exec(select(User).where(User.email == email)).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = save_new_user(session, email, body, hash_password(body.password))
    return {"token": create_token(user.id)}


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == body.email.lower())).first()
    if (
        user is None
        or user.password_hash is None
        or not verify_password(body.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return {"token": create_token(user.id)}


@router.get("/me", response_model=Profile)
def get_profile(user: User = Depends(current_user)):
    return user.model_dump()


@router.put("/me", response_model=Profile)
def update_profile(
    body: Profile,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    apply_profile(user, body)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user.model_dump()


@router.post("/eval/token", response_model=TokenResponse)
def eval_token(body: Profile, session: Session = Depends(get_session)):
    """Required by the contest: a fresh user for every call."""
    user = save_new_user(session, f"eval-{uuid4().hex}@test.twiggy", body)
    return {"token": create_token(user.id)}