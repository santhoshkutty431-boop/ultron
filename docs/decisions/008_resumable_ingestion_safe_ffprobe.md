# ADR-008: Resumable Chunked Media Ingestion & Safe Subprocess FFprobe Execution

## Context
Video creation and repurposing requires processing raw video footage up to 2 hours in duration and multiple gigabytes in size. Direct file uploads can fail due to network interruptions, buffering large files in application memory causes Out-Of-Memory (OOM) crashes, and parsing untrusted user media via shell commands introduces command injection risks.

## Decision
1. **Resumable Chunked Transfer**:
   - Implement chunked upload sessions (`/api/v1/media/upload/init`, `/api/v1/media/upload/chunk`, `/api/v1/media/upload/complete`, `/api/v1/media/upload/cancel`).
   - Default to 5MB chunks. Chunks are validated individually via SHA-256 and written atomically to isolated temporary session directories.
   - Upon final completion, chunks are reassembled in strictly sorted order, a full file SHA-256 hash is computed, and compared against client expected hash.
   - Any corruption or mismatch terminates the session and deletes temporary files.

2. **Safe Subprocess Execution**:
   - Invoke `ffprobe` and `ffmpeg` exclusively via argument arrays (`subprocess.run(["ffprobe", ...], shell=False)`).
   - Enforce process timeouts (20 seconds for metadata extraction) to prevent hanging on corrupt or malicious inputs.
   - Reject empty (0-byte) or non-media files with typed exceptions (`CorruptMediaFileError`).
   - Store all original media immutable under `source_media`, while proxies, extracted audio tracks, and waveforms are cataloged separately as `media_assets`.

3. **HTTP 206 Partial Content Streaming**:
   - Support `Range: bytes=start-end` HTTP headers on the media streaming endpoint to enable instant timeline scrubbing in browser video players.

## Status
ACCEPTED (2026-11-08)

## Consequences
- Guaranteed zero memory bloat during massive file uploads.
- Complete resistance to command injection attacks.
- Robust resumability across network drops.
- Fast browser scrubbing through partial range requests.
