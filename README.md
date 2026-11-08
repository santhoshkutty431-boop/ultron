# CREATOR OS

> Professional bilingual (Tamil, English, Tanglish) AI entertainment production platform.

CREATOR OS is an owner-controlled production system designed for original entertainment video creation and long-video-to-short-form repurposing for YouTube Shorts and Instagram Reels.

## Core Principles

1. **Owned Control Plane:** Powered by our central **Creator Brain Core** handler.
2. **Mandatory Human Approval:** Automated publishing cannot be dispatched without explicit, unrevoked owner approval bound to the exact rendered media hash, metadata, platform account, and schedule.
3. **Manual Publishing Guarantee:** Manual export with a complete publishing manifest is always supported independently of API eligibility or provider status.
4. **Zero Fake Capabilities:** Mocks are isolated strictly to testing/demo mode. Providers disclose truthful availability and real execution traces.
5. **Durable Workflows:** Cloud-authoritative workflow states with resume capabilities across PC disconnects.

## Architecture

- **Backend:** Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 (PostgreSQL / SQLite test fallback)
- **Central Control Plane:** Creator Brain Core (`backend/app/modules/creator_brain/`)
- **Durable Orchestration:** Temporal CLI / Server (`temporal server start-dev`)
- **Media Engine:** FFmpeg 9.0.2 + FFprobe with libharfbuzz Tamil shaping support
- **Web Frontend:** Next.js + React + TypeScript + Tailwind CSS
- **Desktop Companion:** Tauri Windows shell / local agent

## Quick Start

### 1. Prerequisites
- Node.js LTS (v20+) & pnpm (v12+)
- Python 3.12+
- FFmpeg 9.0.2+ & FFprobe
- Temporal CLI

### 2. Backend Setup
```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```powershell
pnpm install
pnpm --filter web dev
```

### 4. Running Tests
```powershell
cd backend
pytest -v
```
