# CREATOR OS — Windows Local Development Setup

## Prerequisites Configured
- **Node.js:** v20.18.0 (Installed)
- **pnpm:** 12.18.0 (Installed)
- **Python:** 3.12.5 (Installed)
- **Git:** MinGit 2.56.0.4 (Configured in tools and npm PATH)
- **FFmpeg & FFprobe:** 9.0.2 with libharfbuzz and libass (Configured in tools and npm PATH)
- **Temporal CLI:** 1.10.0 (Configured in tools and npm PATH)

## Environment Setup Steps

### 1. Configure Local Environment Variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```

### 2. Start Temporal Workflow Server
In a dedicated PowerShell terminal:
```powershell
temporal server start-dev
```
The Temporal Web UI will be accessible at `http://localhost:8233` and gRPC endpoint at `localhost:7233`.

### 3. Start Backend API
In a dedicated PowerShell terminal:
```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
FastAPI Swagger documentation will be accessible at `http://localhost:8000/docs`.

### 4. Start Web Application
In a dedicated PowerShell terminal:
```powershell
pnpm install
pnpm --filter web dev
```
Next.js application will be accessible at `http://localhost:3000`.

### 5. Execute Test Suite
```powershell
cd backend
pytest -v
```
