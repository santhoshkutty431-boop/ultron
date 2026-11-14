# ULTRON Voice Engine

## What the chat voice path uses

The JARVIS/ULTRON chat interface uses the browser's Web Speech APIs. Microphone recognition produces text for the existing authenticated command-centre chat endpoint. ULTRON replies are spoken by `speechSynthesis`, using voices provided by the browser or operating system. There is no paid speech API key or per-request voice API charge in this path.

```mermaid
flowchart LR
    U[Owner speaks] --> M[Browser microphone permission]
    M --> R[SpeechRecognition<br/>en-US, en-IN, or ta-IN]
    R -->|transcript| C{Review first or auto-send}
    C -->|review| I[Input box]
    I -->|Send| A[Authenticated command-centre chat]
    C -->|auto-send| A
    A -->|text + detected language| P[Chat response / ULTRON task assessment]
    P --> S[SpeechSynthesis]
    V[Installed browser or OS voice] --> S
    Q[JARVIS or ULTRON delivery profile] --> S
    S --> O[Spoken reply to owner]
```

## Voice controls

- **Voice input language:** English (US), English (India), or Tamil. Browser recognition support varies; Tamil/English code-switching quality depends on the browser's recognizer.
- **JARVIS:** calm, measured system voice profile.
- **ULTRON:** lower-pitched, slightly slower system voice profile. The selected installed voice influences how much the pitch adjustment changes the result.
- **System voice:** choose from voices exposed by the browser/OS, or leave automatic language matching enabled.
- **Test voice:** previews the selected profile and voice.
- **Mic review first:** inserts the recognized transcript into the composer for review.
- **Mic auto-send:** sends each completed recognition result to the existing chat endpoint and speaks its response. It does not keep the microphone open continuously.

Preferences are saved in browser local storage. Mic input requires browser microphone permission. Browser/OS speech synthesis is generally free to use, but installed voice packs and recognition services are device/browser-specific. Do not assume that browser recognition works offline. For fully offline recognition, the existing optional Faster-Whisper adapter needs its Python runtime and model installed; this UI chat path does not currently send microphone audio to that adapter.

## Boundaries

Voice is an input/output layer, not an elevated Windows control channel. The chat endpoint's existing authentication, Guardian checks, connector permissions, and approval flow remain the authority for actions. Speech recognition can mishear; leave **Mic review first** enabled for commands where transcript accuracy matters.
