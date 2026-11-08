import re
from typing import List, Optional, Tuple
from urllib.parse import urlparse


# Safe Platform URL Regex Patterns
YOUTUBE_SHORTS_REGEX = re.compile(r"^/(shorts/)?([A-Za-z0-9_-]{11})$")
YOUTUBE_FIXTURE_REGEX = re.compile(r"^/(shorts/)?(TEST_FIXTURE_[A-Za-z0-9_-]+)$")

INSTAGRAM_REELS_REGEX = re.compile(r"^/reel/([A-Za-z0-9_-]{5,30})/?$")
INSTAGRAM_FIXTURE_REGEX = re.compile(r"^/reel/(TEST_FIXTURE_[A-Za-z0-9_-]+)/?$")

YOUTUBE_DOMAINS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
INSTAGRAM_DOMAINS = {"instagram.com", "www.instagram.com"}


class URLValidationError(ValueError):
    """Raised when a manual publication URL fails safety or platform criteria."""
    pass


def validate_publication_url(
    url: str,
    destination_platforms: Optional[List[str]] = None,
    allow_test_fixture: bool = False
) -> Tuple[bool, str, str, str]:
    """
    Validates user-submitted manual publication URLs with strict platform matching.

    Rules:
      1. Must use HTTPS.
      2. Domain must belong to an approved destination platform.
      3. Path must match exact platform format (YouTube Shorts or Instagram Reels).
      4. Rejects local IPs, localhost, javascript:, data:, and unapproved hosts.
      5. Distinguishes TEST_FIXTURE from OWNER_CONFIRMED_MANUAL.

    Returns:
      (is_valid, platform_name, extracted_id, verification_status)
    """
    clean_url = (url or "").strip()
    if not clean_url:
        raise URLValidationError("Publication URL cannot be empty.")

    try:
        parsed = urlparse(clean_url)
    except Exception as e:
        raise URLValidationError(f"Malformed URL: {e}")

    # Strict HTTPS requirement
    if parsed.scheme.lower() != "https":
        raise URLValidationError("Publication URL must use secure HTTPS protocol.")

    host = (parsed.hostname or "").lower()

    # Reject localhost, local IPs, intranet
    if host in ("localhost", "127.0.0.1", "0.0.0.0") or host.startswith("192.168.") or host.startswith("10."):
        raise URLValidationError("Local or internal network addresses are strictly prohibited.")

    allowed_platforms = [p.upper() for p in (destination_platforms or ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"])]
    path = parsed.path

    # Check YouTube Shorts
    if host in YOUTUBE_DOMAINS:
        if "YOUTUBE_SHORTS" not in allowed_platforms:
            raise URLValidationError("YouTube URL submitted, but YOUTUBE_SHORTS is not in approved destination platforms.")

        # Match real or test fixture
        m_real = YOUTUBE_SHORTS_REGEX.match(path)
        m_fixture = YOUTUBE_FIXTURE_REGEX.match(path) if allow_test_fixture else None

        if m_fixture:
            extracted_id = m_fixture.group(2)
            return True, "YOUTUBE_SHORTS", extracted_id, "TEST_FIXTURE"
        elif m_real:
            extracted_id = m_real.group(2)
            return True, "YOUTUBE_SHORTS", extracted_id, "OWNER_CONFIRMED_MANUAL"
        else:
            raise URLValidationError(
                f"Invalid YouTube Shorts URL format: '{path}'. Expected format: 'https://youtube.com/shorts/<11-char-id>'."
            )

    # Check Instagram Reels
    if host in INSTAGRAM_DOMAINS:
        if "INSTAGRAM_REELS" not in allowed_platforms:
            raise URLValidationError("Instagram URL submitted, but INSTAGRAM_REELS is not in approved destination platforms.")

        m_real = INSTAGRAM_REELS_REGEX.match(path)
        m_fixture = INSTAGRAM_FIXTURE_REGEX.match(path) if allow_test_fixture else None

        if m_fixture:
            extracted_id = m_fixture.group(1)
            return True, "INSTAGRAM_REELS", extracted_id, "TEST_FIXTURE"
        elif m_real:
            extracted_id = m_real.group(1)
            return True, "INSTAGRAM_REELS", extracted_id, "OWNER_CONFIRMED_MANUAL"
        else:
            raise URLValidationError(
                f"Invalid Instagram Reels URL format: '{path}'. Expected format: 'https://instagram.com/reel/<reel-id>/'."
            )

    raise URLValidationError(
        f"Domain '{host}' is not an authorized destination platform (expected YouTube or Instagram)."
    )
