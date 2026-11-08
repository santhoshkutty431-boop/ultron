# CREATOR OS — Database Data Model Specification

All tables utilize UUID primary keys, UTC timestamps (`created_at`, `updated_at`), explicit status enumerations, foreign keys with indexed lookups, and soft-delete/audit retention where appropriate.

## Entity Relationship Overview

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : has
    USERS ||--o{ DEVICES : registers
    USERS ||--o{ PROJECTS : owns
    PROJECTS ||--o{ PROJECT_SETTINGS : configures
    PROJECTS ||--o{ SOURCE_MEDIA : contains
    PROJECTS ||--o{ CLIPS : produces
    PROJECTS ||--o{ VIDEO_VERSIONS : renders
    SOURCE_MEDIA ||--o{ UPLOAD_SESSIONS : tracked_by
    SOURCE_MEDIA ||--o{ TRANSCRIPTS : transcribed_into
    TRANSCRIPTS ||--o{ TRANSCRIPT_SEGMENTS : consists_of
    TRANSCRIPTS ||--o{ SPEAKERS : identifies
    SOURCE_MEDIA ||--o{ SCENES : segmented_into
    SCENES ||--o{ CLIP_CANDIDATES : scored_as
    CLIP_CANDIDATES ||--o{ CLIPS : selected_into
    CLIPS ||--o{ EDIT_DECISIONS : edited_by
    CLIPS ||--o{ VIDEO_VERSIONS : rendered_to
    VIDEO_VERSIONS ||--o{ CAPTIONS : displays
    VIDEO_VERSIONS ||--o{ METADATA_PACKAGES : packaged_with
    VIDEO_VERSIONS ||--o{ APPROVALS : approved_by
    APPROVALS ||--o{ APPROVAL_DESTINATIONS : targets
    APPROVALS ||--o{ PUBLISHING_JOBS : authorizes
    PUBLISHING_JOBS ||--o{ PUBLISHING_ATTEMPTS : executes
    SOCIAL_ACCOUNTS ||--o{ ACCOUNT_CAPABILITIES : reports
    SOCIAL_ACCOUNTS ||--o{ PUBLISHING_JOBS : receives
    USERS ||--o{ AUDIT_LOGS : performs
```

## Mandatory Table Schema Summary

1. `users`: Owner identity, email/username, password hash, role (`OWNER`).
2. `sessions`: Owner web session tokens, expiration, user agent, IP.
3. `devices`: Registered local PC agents, device public key, heartbeat, revoked flag.
4. `projects`: Project record (`ORIGINAL_CREATION` or `LONG_TO_SHORTS`), name, status, language.
5. `project_settings`: Target duration, aspect ratios, caption style, auto-render preferences.
6. `source_media`: Original long-form media files, filename, SHA-256 hash, duration, resolution, codecs, storage URI.
7. `media_assets`: Derived assets (proxies, waveforms, thumbnail extracts, generated clips).
8. `upload_sessions`: Resumable chunked upload tracker, total chunks, received chunks, checksum verification.
9. `transcripts`: Speech-to-text results, language detected, provider model used.
10. `transcript_segments`: Granular timestamped segments (start_ms, end_ms, text, language, speaker_id).
11. `speakers`: Identified speaker labels, name aliases.
12. `scenes`: Visual/shot boundary detections, start/end timestamps, visual transition type.
13. `clip_candidates`: AI-scored highlights, hook score, retention score, punchline score, rationale.
14. `clips`: Accepted/trimmed candidate clips ready for rendering.
15. `edit_decisions`: Reframe coordinates (center-crop / active speaker track), caption font, audio levels.
16. `video_versions`: Immutable rendered video outputs, exact SHA-256 hash, dimensions, duration, storage path.
17. `render_jobs`: FFmpeg worker tasks, progress, duration, error details.
18. `captions`: Burned or sidecar subtitle tracks (SRT, VTT, ASS), language code.
19. `metadata_packages`: Destination-specific titles, descriptions, hashtags, disclosure flags.
20. `social_accounts`: Connected YouTube and Instagram accounts, encrypted OAuth refresh tokens.
21. `account_capabilities`: Real capability inspection results (Shorts eligible, Reels eligible, quota limits).
22. `approvals`: Cryptographically bound owner approval snapshots (media hash, metadata version, destination, schedule).
23. `approval_destinations`: Target platform accounts for an approval.
24. `publishing_jobs`: Scheduled or immediate publishing jobs authorized by an approval.
25. `publishing_attempts`: Individual API dispatch attempts, status codes, platform post ID, errors.
26. `manual_publication_confirmations`: Owner confirmations of manual exports (`OWNER_CONFIRMED_MANUAL`).
27. `analytics_snapshots`: Verified platform analytics data (views, watch time, retention).
28. `provider_configs`: Non-sensitive provider configuration, default models, timeouts.
29. `provider_usage`: Tokens consumed, seconds rendered, API calls, estimated costs.
30. `audit_logs`: Immutable chronological log of all security, project, approval, and publishing actions.
31. `workflow_events`: Temporal durable workflow lifecycle events and checkpoint markers.
