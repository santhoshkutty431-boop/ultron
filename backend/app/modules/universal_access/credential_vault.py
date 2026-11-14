import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.connectors.security.encryption import (
    encrypt_credential,
    decrypt_credential,
    redact_sensitive_data,
)
from backend.app.modules.universal_access.db_models import UltronAccessCredentialRecord, utc_now

logger = get_logger("ultron.access.security.vault")


class CredentialRecordResult(str):
    """
    Dual string/dict result allowing seamless backward-compatibility
    for callers expecting a credential_id string or a dictionary.
    """
    def __new__(cls, credential_id: str, data: Dict[str, Any]):
        obj = super().__new__(cls, credential_id)
        obj._data = data
        return obj

    def __getitem__(self, item):
        if isinstance(item, str):
            return self._data[item]
        return super().__getitem__(item)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return self._data

    def __contains__(self, key: Any) -> bool:
        return key in self._data or super().__contains__(key)


class CredentialVault:
    """
    Secure Credential Storage for Universal Device and Service Access.
    Enforces AES-256 Fernet encryption at rest. Never exposes plaintext secrets in logs or responses.
    """

    def store_credential(
        self,
        target_id: Optional[str] = None,
        credential_type: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        expires_in_days: Optional[int] = None,
        expires_at: Optional[Any] = None,
        db: Optional[Session] = None,
        **kwargs,
    ) -> CredentialRecordResult:
        """
        Encrypts and stores a credential payload for a device or service.
        Returns masked metadata without plaintext secrets.
        Accepts positional or keyword arguments.
        """
        target = target_id or kwargs.get("target_id", "")
        ctype = credential_type or kwargs.get("credential_type", "API_KEY")
        p_load = payload if payload is not None else kwargs.get("payload", {})
        if "db" in kwargs and db is None:
            db = kwargs.pop("db")

        if not target:
            raise ValueError("target_id is required to store credential.")
        if not p_load:
            raise ValueError("payload cannot be empty.")

        encrypted_str = encrypt_credential(p_load)
        exp_date = expires_at or kwargs.get("expires_at")
        if expires_in_days and not exp_date:
            exp_date = utc_now() + datetime.timedelta(days=expires_in_days)

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            # Check if active credential already exists for this target
            existing = (
                db.query(UltronAccessCredentialRecord)
                .filter(
                    UltronAccessCredentialRecord.target_id == target,
                    UltronAccessCredentialRecord.is_active == True,
                )
                .first()
            )
            if existing:
                existing.is_active = False

            record = UltronAccessCredentialRecord(
                target_id=target,
                credential_type=str(ctype).upper(),
                encrypted_payload=encrypted_str,
                is_active=True,
                expires_at=exp_date,
            )
            db.add(record)
            db.commit()
            db.refresh(record)

            masked_meta = record.to_dict()
            logger.info(f"Credential securely stored for target: {target} (type: {ctype})")
            return CredentialRecordResult(record.credential_id, masked_meta)
        finally:
            if owns_session:
                db.close()

    def get_credential_payload(self, target_or_cred_id: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        """
        Retrieves and decrypts credential payload for internal adapter execution ONLY.
        Must NEVER be called directly from user-facing APIs.
        """
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = (
                db.query(UltronAccessCredentialRecord)
                .filter(
                    or_(
                        UltronAccessCredentialRecord.credential_id == target_or_cred_id,
                        UltronAccessCredentialRecord.target_id == target_or_cred_id,
                    ),
                    UltronAccessCredentialRecord.is_active == True,
                )
                .order_by(UltronAccessCredentialRecord.created_at.desc())
                .first()
            )
            if not record:
                return None

            # Expiration check
            if record.expires_at and record.expires_at < utc_now():
                logger.warning(f"Credential for target {target_or_cred_id} has expired.")
                return None

            return decrypt_credential(record.encrypted_payload)
        finally:
            if owns_session:
                db.close()

    def list_credentials(self, target_id: Optional[str] = None, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        """
        Lists stored credentials with strictly masked payloads (zero plaintext secrets).
        """
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            query = db.query(UltronAccessCredentialRecord)
            if target_id:
                query = query.filter(UltronAccessCredentialRecord.target_id == target_id)
            records = query.order_by(UltronAccessCredentialRecord.created_at.desc()).all()
            return [r.to_dict() for r in records]
        finally:
            if owns_session:
                db.close()

    def revoke_credential(self, credential_id: str, db: Optional[Session] = None) -> bool:
        """Revokes a specific credential by credential_id or target_id."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronAccessCredentialRecord).filter(
                or_(
                    UltronAccessCredentialRecord.credential_id == credential_id,
                    UltronAccessCredentialRecord.target_id == credential_id,
                ),
                UltronAccessCredentialRecord.is_active == True,
            ).first()
            if record:
                record.is_active = False
                record.updated_at = utc_now()
                db.commit()
                logger.info(f"Credential revoked: {credential_id}")
                return True
            return False
        finally:
            if owns_session:
                db.close()


global_credential_vault = CredentialVault()
