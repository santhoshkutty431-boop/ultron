import datetime
from typing import Optional
from fastapi import APIRouter, Cookie, Depends, HTTPException, Header, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.core.security import generate_session_token, hash_password, verify_password
from backend.app.db.models import Session as DBSession, User
from backend.app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


class InitOwnerRequest(BaseModel):
    username: str
    password: str
    email: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: str
    username: str
    email: Optional[str] = None
    role: str
    is_active: bool


def get_current_owner(
    x_session_token: Optional[str] = Header(None),
    creator_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db)
) -> User:
    """Enforces single-owner authorization on private routes."""
    token = x_session_token or creator_session
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session token required."
        )

    db_sess = (
        db.query(DBSession)
        .filter(DBSession.session_token == token)
        .first()
    )

    if not db_sess:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session."
        )

    expires = db_sess.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=datetime.timezone.utc)

    if expires < datetime.datetime.now(datetime.timezone.utc):
        db.delete(db_sess)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired. Please sign in again."
        )

    user = db.query(User).filter(User.id == db_sess.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or not found."
        )

    return user


@router.get("/status")
def auth_status(db: Session = Depends(get_db)):
    """Check if owner is initialized."""
    owner_exists = db.query(User).filter(User.role == "OWNER").first() is not None
    return {"owner_initialized": owner_exists}


@router.post("/init", response_model=UserResponse)
def initialize_owner(req: InitOwnerRequest, db: Session = Depends(get_db)):
    """Bootstrap the initial owner account if none exists."""
    existing_owner = db.query(User).filter(User.role == "OWNER").first()
    if existing_owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owner account already initialized. Please log in."
        )

    new_owner = User(
        username=req.username.strip(),
        email=req.email.strip() if req.email else None,
        hashed_password=hash_password(req.password),
        role="OWNER",
        is_active=True
    )
    db.add(new_owner)
    db.commit()
    db.refresh(new_owner)

    return UserResponse(
        id=new_owner.id,
        username=new_owner.username,
        email=new_owner.email,
        role=new_owner.role,
        is_active=new_owner.is_active
    )


@router.post("/login")
def login(req: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Sign in as owner and receive session token."""
    user = db.query(User).filter(User.username == req.username.strip()).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    token = generate_session_token()
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=7)

    db_sess = DBSession(
        user_id=user.id,
        session_token=token,
        expires_at=expires
    )
    db.add(db_sess)
    db.commit()

    # Set secure HttpOnly cookie
    response.set_cookie(
        key="creator_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=False  # Allow local HTTP development
    )

    return {
        "session_token": token,
        "expires_at": expires.isoformat(),
        "user": {
            "id": user.id,
            "username": user.username,
            "role": user.role
        }
    }


@router.get("/me", response_model=UserResponse)
def get_me(owner: User = Depends(get_current_owner)):
    return UserResponse(
        id=owner.id,
        username=owner.username,
        email=owner.email,
        role=owner.role,
        is_active=owner.is_active
    )


@router.post("/logout")
def logout(
    response: Response,
    x_session_token: Optional[str] = Header(None),
    creator_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db)
):
    token = x_session_token or creator_session
    if token:
        db.query(DBSession).filter(DBSession.session_token == token).delete()
        db.commit()
    response.delete_cookie(key="creator_session")
    return {"message": "Successfully signed out."}
