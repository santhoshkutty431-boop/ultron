# CREATOR OS — Security Baseline & Policies

## 1. Single-Owner Authorization
- **Release 1 Scope:** Single authenticated owner.
- Every mutating private route verifies owner session authentication server-side.
- Secure, HttpOnly, SameSite cookies for web browser sessions.
- CSRF protection for all state-changing endpoints.

## 2. OAuth & Secret Encryption
- Third-party social tokens (YouTube Google OAuth, Instagram Meta OAuth) are encrypted at rest using AES-256-GCM / Fernet via `SECRET_ENCRYPTION_KEY`.
- Refresh tokens are decrypted only in memory at the exact moment of an authorized API call.
- Refresh tokens are never exposed to frontend JavaScript, desktop renderer processes, client API responses, or logs.

## 3. Approval Gateway Boundary
- Automated publishing dispatches strictly require a valid, active approval record in the database.
- Any discrepancy between the approval snapshot and current media hash, metadata version, destination account, or schedule triggers immediate rejection (`HTTP 403 Forbidden`).
- AI agents, workers, and background tasks cannot create or forge approvals.

## 4. Media Processing Defenses
- FFmpeg and FFprobe are strictly executed with argument lists (e.g., `["ffmpeg", "-i", input_path, ...]`) and never passed as concatenated shell strings (`shell=False`).
- Input filenames and media metadata are sanitized to prevent command injection, directory traversal, or file overwrite attacks.
- Uploaded media streams are validated against MIME types and container magic bytes.

## 5. Logging & Redaction
- All loggers are wrapped with an automated secret sanitizer that scrubs API keys, bearer tokens, passwords, and OAuth secrets before writing to disk or stdout.
- Stack traces returned to the client in production mode redact internal environment variables and file paths.
