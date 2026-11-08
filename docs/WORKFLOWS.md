# CREATOR OS — Workflow State Machines

## 1. Original Creation Workflow

```mermaid
stateDiagram-v2
    [*] --> DraftBrief: Owner enters creative brief
    DraftBrief --> PlanGenerated: Creator Brain parses intent & plans tasks
    PlanGenerated --> ScriptGenerated: Scriptwriter generates dialogue & scenes
    ScriptGenerated --> StoryboardReady: Scene breakdown & asset prompts generated
    StoryboardReady --> AssetsGenerated: Voice, image, video assets generated
    AssetsGenerated --> RenderedPreview: FFmpeg stitches timeline & burns captions
    RenderedPreview --> NeedsReview: Video ready for owner review
    NeedsReview --> NeedsReview: Edit / regenerate scene
    NeedsReview --> Approved: Owner approves exact version & metadata
    Approved --> Published: Dispatched via AUTO_API or exported via MANUAL_EXPORT
    Published --> [*]
```

## 2. Long-to-Shorts Workflow

```mermaid
stateDiagram-v2
    [*] --> UploadInitiated: Video selected from PC
    UploadInitiated --> UploadingChunks: Resumable chunked upload
    UploadingChunks --> Ingested: SHA-256 verified, FFprobe extracts metadata
    Ingested --> Transcribing: Audio extracted & transcribed with timestamps
    Transcribing --> Analyzing: Scene detection, speaker diarization, visual cues
    Analyzing --> ScoredCandidates: Multi-signal highlight candidates scored
    ScoredCandidates --> CandidateReview: Owner reviews candidates & trims
    CandidateReview --> RenderingClips: FFmpeg reframes to 9:16 & shapes Tamil captions
    RenderingClips --> ReviewReady: Rendered MP4 version hash stored
    ReviewReady --> Approved: Owner approves exact version & destination
    Approved --> Dispatched: Publishing job executed
    Dispatched --> [*]
```

## 3. Approval & Publishing State Machine

```mermaid
stateDiagram-v2
    [*] --> Staging: Derived video version created
    Staging --> ApprovalRequired: Owner reviews video & metadata package
    ApprovalRequired --> Approved: Explicit owner approval signed with media SHA-256
    Approved --> InvalidationPending: Owner modifies video, captions, or metadata
    InvalidationPending --> ApprovalRequired: Approval revoked, re-approval required
    
    Approved --> PublishingDispatch: Publish trigger (Immediate or Scheduled)
    PublishingDispatch --> AutoApiPublish: API Eligible & Configured
    PublishingDispatch --> ManualExport: Manual mode selected or API ineligible
    
    AutoApiPublish --> VerifiedPublished: Official API confirms publication
    ManualExport --> OwnerConfirmed: Owner uploads manually and confirms URL
    
    VerifiedPublished --> [*]
    OwnerConfirmed --> [*]
```
