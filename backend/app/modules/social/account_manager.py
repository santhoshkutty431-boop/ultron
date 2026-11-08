"""
CREATOR OS — Social Account Manager
Manages social account connections, AES-256-GCM credential persistence,
automated token refreshment, connection health checks, and eligibility enforcement.
"""

import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import OAuthState, SocialAccount, User, utc_now
from backend.app.modules.social.crypto import (
    decrypt_social_token,
    encrypt_social_token,
    mask_social_token,
)
from backend.app.modules.social.instagram_adapter import (
    IneligibleAccountError,
    InstagramReelsAdapter,
)
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter

logger = get_logger("creator_os.social.account_manager")


class AccountManagerError(Exception):
    pass


class SocialAccountManager:
    """
    Coordinates multi-platform account lifecycle and credential security.
    """

    def __init__(
        self,
        youtube_adapter: Optional[YouTubeShortsAdapter] = None,
        instagram_adapter: Optional[InstagramReelsAdapter] = None,
    ):
        self.youtube = youtube_adapter or YouTubeShortsAdapter()
        self.instagram = instagram_adapter or InstagramReelsAdapter()

    def list_accounts(self, db: Session, user_id: str) -> List[Dict[str, Any]]:
        """Returns all connected social accounts with masked tokens and health state."""
        accounts = db.query(SocialAccount).filter(SocialAccount.user_id == user_id).all()
        results: List[Dict[str, Any]] = []

        now = utc_now()
        for acc in accounts:
            is_expired = False
            if acc.token_expires_at:
                exp = acc.token_expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=datetime.timezone.utc)
                if exp < now:
                    is_expired = True

            results.append({
                "id": acc.id,
                "platform": acc.platform,
                "account_type": acc.account_type,
                "account_id": acc.account_id,
                "account_handle": acc.account_handle,
                "account_name": acc.account_name,
                "profile_image_url": acc.profile_image_url,
                "status": "EXPIRED" if is_expired and acc.status == "CONNECTED" else acc.status,
                "connection_health": "DEGRADED" if is_expired else acc.connection_health,
                "connection_error": acc.connection_error,
                "scopes": acc.scopes or [],
                "token_expires_at": acc.token_expires_at.isoformat() if acc.token_expires_at else None,
                "is_expired": is_expired,
                "last_verified_at": acc.last_verified_at.isoformat() if acc.last_verified_at else None,
                "created_at": acc.created_at.isoformat(),
            })
        return results

    def connect_youtube_account(
        self,
        db: Session,
        user_id: str,
        code: str,
        redirect_uri: str,
    ) -> SocialAccount:
        """
        Exchanges Google auth code, retrieves channel metadata, encrypts tokens,
        and saves SocialAccount record.
        """
        tokens = self.youtube.exchange_code(code=code, redirect_uri=redirect_uri)
        access_token = tokens["access_token"]
        refresh_token = tokens.get("refresh_token")
        expires_in = tokens.get("expires_in", 3600)

        profile = self.youtube.get_channel_profile(access_token)
        channel_id = profile["channel_id"]

        now = utc_now()
        expires_at = now + datetime.timedelta(seconds=expires_in)

        # Check existing connection for this channel
        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.user_id == user_id, SocialAccount.account_id == channel_id)
            .first()
        )

        enc_access = encrypt_social_token(access_token)
        enc_refresh = encrypt_social_token(refresh_token) if refresh_token else (account.encrypted_refresh_token if account else None)

        if not account:
            account = SocialAccount(
                user_id=user_id,
                platform="YOUTUBE",
                account_type="YOUTUBE_CHANNEL",
                account_id=channel_id,
                account_handle=profile.get("handle") or f"@{profile['title'].replace(' ', '')}",
                account_name=profile["title"],
                profile_image_url=profile.get("profile_image_url"),
                encrypted_access_token=enc_access,
                encrypted_refresh_token=enc_refresh,
                token_expires_at=expires_at,
                scopes=self.youtube.SCOPES,
                status="CONNECTED",
                connection_health="HEALTHY",
                last_verified_at=now,
            )
            db.add(account)
        else:
            account.account_name = profile["title"]
            account.account_handle = profile.get("handle", account.account_handle)
            account.profile_image_url = profile.get("profile_image_url", account.profile_image_url)
            account.encrypted_access_token = enc_access
            if enc_refresh:
                account.encrypted_refresh_token = enc_refresh
            account.token_expires_at = expires_at
            account.status = "CONNECTED"
            account.connection_health = "HEALTHY"
            account.connection_error = None
            account.last_verified_at = now

        db.commit()
        db.refresh(account)
        logger.info(f"Connected YouTube channel: {account.account_name} ({account.account_id})")
        return account

    def connect_instagram_account(
        self,
        db: Session,
        user_id: str,
        code: str,
        redirect_uri: str,
    ) -> SocialAccount:
        """
        Exchanges Meta auth code, validates linked Instagram Professional Creator/Business account,
        encrypts long-lived tokens, and saves SocialAccount record.
        """
        tokens = self.instagram.exchange_code(code=code, redirect_uri=redirect_uri)
        access_token = tokens["access_token"]
        expires_in = tokens.get("expires_in", 5184000)  # default 60 days

        # Eligibility check
        profile = self.instagram.verify_and_get_instagram_account(access_token)
        ig_user_id = profile["instagram_user_id"]

        now = utc_now()
        expires_at = now + datetime.timedelta(seconds=expires_in)

        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.user_id == user_id, SocialAccount.account_id == ig_user_id)
            .first()
        )

        enc_access = encrypt_social_token(access_token)

        if not account:
            account = SocialAccount(
                user_id=user_id,
                platform="INSTAGRAM",
                account_type=profile["account_type"],
                account_id=ig_user_id,
                account_handle=f"@{profile['username']}",
                account_name=profile["name"],
                profile_image_url=profile.get("profile_image_url"),
                encrypted_access_token=enc_access,
                token_expires_at=expires_at,
                scopes=self.instagram.SCOPES,
                status="CONNECTED",
                connection_health="HEALTHY",
                eligibility_json={
                    "facebook_page_id": profile.get("facebook_page_id"),
                    "facebook_page_name": profile.get("facebook_page_name"),
                    "is_professional": True,
                },
                last_verified_at=now,
            )
            db.add(account)
        else:
            account.account_name = profile["name"]
            account.account_handle = f"@{profile['username']}"
            account.profile_image_url = profile.get("profile_image_url", account.profile_image_url)
            account.encrypted_access_token = enc_access
            account.token_expires_at = expires_at
            account.status = "CONNECTED"
            account.connection_health = "HEALTHY"
            account.connection_error = None
            account.last_verified_at = now

        db.commit()
        db.refresh(account)
        logger.info(f"Connected Instagram account: {account.account_handle} ({account.account_id})")
        return account

    def get_valid_access_token(self, db: Session, account: SocialAccount) -> str:
        """
        Retrieves decrypted access token, automatically triggering refresh if near expiry.
        """
        if not account.encrypted_access_token:
            raise AccountManagerError(f"No access token stored for account {account.id}")

        now = utc_now()
        # If token expires in less than 5 minutes, attempt automated refresh
        needs_refresh = False
        if account.token_expires_at:
            exp = account.token_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=datetime.timezone.utc)
            if exp <= now + datetime.timedelta(minutes=5):
                needs_refresh = True

        if needs_refresh:
            if account.platform == "YOUTUBE" and account.encrypted_refresh_token:
                try:
                    raw_refresh = decrypt_social_token(account.encrypted_refresh_token)
                    refreshed = self.youtube.refresh_access_token(raw_refresh)
                    new_token = refreshed["access_token"]
                    expires_in = refreshed.get("expires_in", 3600)

                    account.encrypted_access_token = encrypt_social_token(new_token)
                    account.token_expires_at = now + datetime.timedelta(seconds=expires_in)
                    account.connection_health = "HEALTHY"
                    account.connection_error = None
                    account.last_verified_at = now
                    db.commit()
                    return new_token
                except Exception as e:
                    logger.error(f"Failed to auto-refresh YouTube token: {e}")
                    account.connection_health = "DEGRADED"
                    account.connection_error = str(e)
                    db.commit()
            elif account.platform == "INSTAGRAM":
                # Instagram long-lived tokens can be refreshed before 60-day expiry
                pass

        return decrypt_social_token(account.encrypted_access_token)

    def check_health(self, db: Session, account_id: str, user_id: str) -> Dict[str, Any]:
        """Runs live health check against platform APIs."""
        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.id == account_id, SocialAccount.user_id == user_id)
            .first()
        )
        if not account:
            raise AccountManagerError("Social account not found.")

        now = utc_now()
        try:
            token = self.get_valid_access_token(db, account)
            if account.platform == "YOUTUBE":
                self.youtube.get_channel_profile(token)
            elif account.platform == "INSTAGRAM":
                self.instagram.verify_and_get_instagram_account(token)

            account.connection_health = "HEALTHY"
            account.connection_error = None
            account.status = "CONNECTED"
            account.last_verified_at = now
            db.commit()
            return {"status": "HEALTHY", "account_id": account.id, "last_verified_at": now.isoformat()}
        except Exception as e:
            account.connection_health = "ERROR"
            account.connection_error = str(e)
            if "expired" in str(e).lower() or "revoked" in str(e).lower():
                account.status = "REQUIRES_REAUTH"
            db.commit()
            return {"status": account.connection_health, "error": str(e)}

    def disconnect_account(self, db: Session, account_id: str, user_id: str) -> bool:
        """Disconnects account and deletes encrypted tokens."""
        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.id == account_id, SocialAccount.user_id == user_id)
            .first()
        )
        if not account:
            raise AccountManagerError("Social account not found.")

        account.encrypted_access_token = None
        account.encrypted_refresh_token = None
        account.status = "DISCONNECTED"
        account.connection_health = "DEGRADED"
        account.connection_error = "Account manually disconnected by user."
        db.commit()
        logger.info(f"Disconnected social account: {account.id}")
        return True
