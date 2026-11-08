# CREATOR OS — Test Inventory Baseline

This document catalogs test cases, categories, requirement mappings, and execution status. The target test suite comprises **1,000+ distinct, meaningful automated test cases**.

## Test Distribution & Allocation

| Category | Target Volume | Range Allocation | Requirement Mappings |
| :--- | :--- | :--- | :--- |
| **Creator Brain Core** | 180 tests | `TEST-BRAIN-001` to `TEST-BRAIN-180` | `REQ-CORE-001`, `REQ-CORE-002`, `REQ-CORE-003`, `REQ-LANG-003` |
| **Backend & Domain APIs** | 160 tests | `TEST-API-001` to `TEST-API-160` | `REQ-SEC-001`, `REQ-MEDIA-001`, `REQ-APPROVAL-003` |
| **Media Processing** | 130 tests | `TEST-MEDIA-001` to `TEST-MEDIA-130` | `REQ-MEDIA-002`, `REQ-MEDIA-003`, `REQ-MEDIA-005` |
| **Workflow & Recovery** | 130 tests | `TEST-WORK-001` to `TEST-WORK-130` | `REQ-WORKFLOW-001`, `REQ-WORKFLOW-002` |
| **Tamil / English / Tanglish**| 110 tests | `TEST-LANG-001` to `TEST-LANG-110` | `REQ-LANG-001`, `REQ-LANG-002`, `REQ-LANG-004` |
| **Frontend & UX** | 100 tests | `TEST-UI-001` to `TEST-UI-100` | `REQ-UI-001`, `REQ-UI-002` |
| **Provider Contracts** | 80 tests | `TEST-PROV-001` to `TEST-PROV-080` | `REQ-CORE-002`, `REQ-PUB-001` |
| **Security & Approval** | 60 tests | `TEST-SEC-001` to `TEST-SEC-060` | `REQ-APPROVAL-001`, `REQ-APPROVAL-004`, `REQ-SEC-002` |
| **End-to-End Workflows** | 30 tests | `TEST-E2E-001` to `TEST-E2E-030` | `REQ-ORIG-001`, `REQ-PUB-002` |
| **Performance & Resilience** | 20 tests | `TEST-PERF-001` to `TEST-PERF-020` | `REQ-MEDIA-001`, `REQ-WORKFLOW-001` |
| **Total** | **1,000+** | | |

## Initial Key Test Cases Defined

- `TEST-BRAIN-001`: Natural language Tamil intent parsing produces valid typed intent with language tag `ta`.
- `TEST-BRAIN-002`: Tanglish code-switched intent correctly extracts duration and theme.
- `TEST-BRAIN-003`: Creator Brain task planner produces deterministic DAG with dependency topological sorting.
- `TEST-BRAIN-004`: Creator Brain policy rejects any task attempting to self-issue publishing approval.
- `TEST-BRAIN-005`: Creator Brain truthfully returns `NOT_CONFIGURED` when provider credentials are empty.
- `TEST-MEDIA-001`: Resumable chunked upload handles interrupted transfer and verifies SHA-256.
- `TEST-MEDIA-002`: FFprobe safely extracts duration, video stream, and audio stream without shell injection.
- `TEST-LANG-001`: FFmpeg with libharfbuzz and Noto Sans Tamil correctly shapes Tamil ligatures into test video.
- `TEST-APPR-001`: Modifying video version hash invalidates existing approval.
- `TEST-APPR-002`: Modifying video title or captions invalidates existing approval.
- `TEST-PUB-001`: `MANUAL_EXPORT` produces complete ZIP archive with MP4, manifest, and SRT without external credentials.
