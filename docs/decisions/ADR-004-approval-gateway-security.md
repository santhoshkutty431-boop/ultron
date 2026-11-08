# ADR-004: Cryptographic Immutable Approval Gateway

## Context
Accidental, unauthorized, or malformed automated publishing to social platforms (YouTube Shorts, Instagram Reels) creates immediate brand and compliance damage. The system requires an infallible human approval gate.

## Decision
1. Human approval is enforced at the backend publishing service, not as a UI client-side check.
2. Every approval is cryptographically bound to:
   - Owner identity and timestamp
   - Project ID and immutable video version ID
   - SHA-256 hash of the exact rendered MP4 file
   - Target social platform account ID
   - Exact metadata package version (title, description, tags, captions, disclosure flags)
   - Publishing method (`AUTO_API` or `MANUAL_EXPORT`)
   - Exact scheduled publishing time window
3. Any alteration to the video file, captions, crop, title, description, or target account immediately invalidates the approval token.
4. AI agents (including Creator Brain) are strictly forbidden from issuing approvals or invoking publishing adapters.
5. In the absence of an active, valid approval matching all parameters, publishing dispatch returns HTTP 403 Forbidden.

## Consequences
- Impossible for unapproved media or altered metadata to reach external platforms.
- Complete auditability for all publishing activities.
