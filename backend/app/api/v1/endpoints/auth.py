import datetime
import ipaddress
from typing import Optional
from urllib.parse import urlparse
from fastapi import APIRouter, Cookie, Depends, HTTPException, Header, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from backend.app.db.models import AuditLog, Session as DBSession, User
from backend.app.db.session import get_db
from backend.app.core.config import settings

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


def log_auth_event(db: Session, actor_id: str, action: str, details: dict):
    """Helper to record immutable audit log for authentication events."""
    try:
        entry = AuditLog(
            actor_id=actor_id,
            action=action,
            resource_type="AUTH",
            resource_id=actor_id,
            details=details
        )
        db.add(entry)
        db.commit()
    except Exception:
        db.rollback()


def get_current_owner(
    request: Request,
    x_session_token: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    creator_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db)
) -> User:
    """Enforces single-owner authorization on private routes."""
    bearer_token = None
    if authorization and authorization.startswith("Bearer "):
        bearer_token = authorization.split("Bearer ", 1)[1].strip()

    # Keep bearer credentials out of URLs, where proxies, browser history, and access logs can retain them.
    resolved_token = bearer_token or x_session_token or creator_session
    if not resolved_token:
        if _is_loopback_trusted_request(request):
            local_owner = (
                db.query(User)
                .filter(User.role == "OWNER", User.is_active.is_(True))
                .first()
            )
            if local_owner:
                return local_owner
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session token required."
        )

    db_sess = (
        db.query(DBSession)
        .filter(DBSession.session_token == resolved_token)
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

    if user.role.upper() != "OWNER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This session does not have owner privileges."
        )

    return user


def _is_loopback_trusted_request(request: Request) -> bool:
    """Allow passwordless local use only in the explicitly local development mode."""
    if not settings.ULTRON_LOCAL_TRUSTED_MODE or settings.APP_ENV.lower() in {"production", "prod"}:
        return False

    peer = request.client.host if request.client else ""
    try:
        if not ipaddress.ip_address(peer).is_loopback:
            return False
    except ValueError:
        return False

    # Next.js may proxy API requests to localhost. Honor the browser's origin and
    # forwarded host so an internet-hosted Next.js page cannot inherit this mode.
    for header_name in ("origin", "x-forwarded-host"):
        value = request.headers.get(header_name)
        if not value:
            continue
        value = value.split(",", 1)[0].strip()
        parsed = urlparse(value if "://" in value else f"http://{value}")
        host = parsed.hostname or ""
        if host.lower() == "localhost":
            continue
        try:
            if not ipaddress.ip_address(host).is_loopback:
                return False
        except ValueError:
            return False
    return True


@router.get("/status")
def auth_status(db: Session = Depends(get_db)):
    """Check if owner is initialized."""
    owner_exists = db.query(User).filter(User.role == "OWNER").first() is not None
    return {"owner_initialized": owner_exists}


@router.post("/init", response_model=UserResponse)
def initialize_owner(req: InitOwnerRequest, request: Request, db: Session = Depends(get_db)):
    """Bootstrap the initial owner account if none exists using Argon2id."""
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

    log_auth_event(
        db,
        actor_id=new_owner.id,
        action="AUTH_OWNER_INITIALIZED",
        details={"username": new_owner.username, "ip": request.client.host if request.client else "unknown"}
    )

    return UserResponse(
        id=new_owner.id,
        username=new_owner.username,
        email=new_owner.email,
        role=new_owner.role,
        is_active=new_owner.is_active
    )


@router.post("/login")
def login(req: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    """Sign in as owner with rate limiting, Argon2id verification, and audit logging."""
    ip = request.client.host if request.client else "127.0.0.1"
    rate_key = f"{ip}:{req.username.strip()}"

    # Check brute force rate limit
    is_limited, retry_after = login_rate_limiter.is_rate_limited(rate_key)
    if is_limited:
        log_auth_event(
            db,
            actor_id="anonymous",
            action="AUTH_LOGIN_RATE_LIMITED",
            details={"username": req.username, "ip": ip, "retry_after": retry_after}
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please wait {retry_after} seconds before trying again.",
            headers={"Retry-After": str(retry_after)}
        )

    user = db.query(User).filter(User.username == req.username.strip()).first()
    if not user or not verify_password(req.password, user.hashed_password):
        login_rate_limiter.record_failure(rate_key)
        log_auth_event(
            db,
            actor_id=user.id if user else "unknown",
            action="AUTH_LOGIN_FAILED",
            details={"attempted_username": req.username, "ip": ip}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    # Success: reset rate limit attempts
    login_rate_limiter.reset(rate_key)

    token = generate_session_token()
    csrf_token = generate_csrf_token()
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=7)

    db_sess = DBSession(
        user_id=user.id,
        session_token=token,
        expires_at=expires,
        ip_address=ip
    )
    db.add(db_sess)
    db.commit()

    # Set secure HttpOnly session cookie
    response.set_cookie(
        key="creator_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.APP_ENV.lower() in {"production", "prod"},
    )

    # Set CSRF cookie (readable by JS to include in X-CSRF-Token header)
    response.set_cookie(
        key="creator_csrf",
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.APP_ENV.lower() in {"production", "prod"},
    )

    log_auth_event(
        db,
        actor_id=user.id,
        action="AUTH_LOGIN_SUCCESS",
        details={"username": user.username, "ip": ip}
    )

    return {
        "session_token": token,
        "access_token": token,
        "token_type": "bearer",
        "csrf_token": csrf_token,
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
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    token = x_session_token or creator_session
    if token:
        db.query(DBSession).filter(DBSession.session_token == token).delete()
        db.commit()

    response.delete_cookie(key="creator_session")
    response.delete_cookie(key="creator_csrf")

    log_auth_event(
        db,
        actor_id=owner.id,
        action="AUTH_LOGOUT",
        details={"username": owner.username}
    )

    return {"message": "Successfully signed out."}
