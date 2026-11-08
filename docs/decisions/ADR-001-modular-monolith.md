# ADR-001: Modular Monolith Architecture

## Context
CREATOR OS requires extensive capabilities: video ingestion, multi-signal AI analysis, timeline editing, FFmpeg rendering, approval gates, social publishing, and observability. Creating separate microservices from day one introduces network latency, deployment overhead, and complex inter-service synchronization.

## Decision
Implement CREATOR OS as a **modular monolith** with FastAPI, paired with independent asynchronous worker processes orchestrated by Temporal. Each domain (`auth`, `creator_brain`, `projects`, `media`, `transcription`, `analysis`, `highlights`, `creation`, `editing`, `rendering`, `approval`, `publishing`, `analytics`) is a strictly isolated internal module with typed interfaces.

## Consequences
- Single unified codebase and simpler local development.
- Strong internal boundaries allow extracting individual microservices later if scaling demands it.
- Database access and transactions remain clean and unified.
