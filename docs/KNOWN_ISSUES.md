# CREATOR OS — Known Issues & Technical Debt Tracker

| Issue ID | Severity | Component | Summary | Workaround / Mitigation | Action Owner | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **ISSUE-001** | Low | Environment | Docker Desktop is not installed on the local Windows PC. | Temporal runs standalone via `temporal server start-dev`. PostgreSQL runs as a native Windows service or SQLite development fallback. S3 object storage can run via local filesystem storage driver. | Systems / DevOps | MITIGATED |
| **ISSUE-002** | Medium | Database | Local PostgreSQL service `postgresql-x64-15` requires existing user credentials. | Support dual dialect in SQLAlchemy: SQLite local dev/test database and PostgreSQL staging/production database via `DATABASE_URL`. | Backend Lead | MITIGATED |
| **ISSUE-003** | Low | Providers | External AI provider credentials (OpenAI, Gemini, Anthropic, ElevenLabs, etc.) are unconfigured in initial development. | System gracefully reports truthful `NOT_CONFIGURED` status. Creator Brain explains exact unconfigured providers; manual export paths remain active. | Creator Brain Lead | DOCUMENTED |
| **ISSUE-004** | Low | Dependencies | FastAPI requires `python-multipart` for streaming chunked file uploads. | Installed `python-multipart-0.0.33` into Python 3.12 environment. | Backend Lead | RESOLVED |
| **ISSUE-005** | Low | Windows Subprocess | Direct execution of `ffmpeg` and `ffprobe` in Windows requires `.exe` resolution to avoid spawning shell interpreters. | Installed `ffmpeg.exe` and `ffprobe.exe` shims in npm path; `shutil.which` and candidate fallbacks resolve full executable paths. | Backend Lead | RESOLVED |
