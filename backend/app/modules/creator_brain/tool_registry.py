from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel


class CreatorToolDefinition(BaseModel):
    name: str
    description: str
    permission_level: str  # OWNER, CREATOR_AGENT, SYSTEM
    is_idempotent: bool
    timeout_seconds: int
    input_schema: Dict[str, Any]


class ToolRegistry:
    """Allowlisted typed registry of creator tools. Forbids arbitrary execution."""

    def __init__(self):
        self._tools: Dict[str, CreatorToolDefinition] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        self.register(
            CreatorToolDefinition(
                name="generate_script",
                description="Generates a structured video script with scene beats and dialogue.",
                permission_level="CREATOR_AGENT",
                is_idempotent=True,
                timeout_seconds=60,
                input_schema={"topic": "str", "duration": "int", "language": "str"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="generate_storyboard",
                description="Creates scene descriptions and visual prompts for video generation.",
                permission_level="CREATOR_AGENT",
                is_idempotent=True,
                timeout_seconds=60,
                input_schema={"duration": "int"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="extract_audio",
                description="Extracts audio stream from long-form video using FFmpeg.",
                permission_level="SYSTEM",
                is_idempotent=True,
                timeout_seconds=120,
                input_schema={"source_media_id": "str"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="transcribe_audio",
                description="Transcribes audio with word and segment timestamps in Tamil, English, or Tanglish.",
                permission_level="CREATOR_AGENT",
                is_idempotent=True,
                timeout_seconds=300,
                input_schema={"audio_path": "str", "language": "str"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="detect_scenes",
                description="Detects visual scene transitions and shot boundaries.",
                permission_level="SYSTEM",
                is_idempotent=True,
                timeout_seconds=180,
                input_schema={"source_media_id": "str"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="generate_highlight_candidates",
                description="Scores and generates candidate highlight moments from transcripts and scene signals.",
                permission_level="CREATOR_AGENT",
                is_idempotent=True,
                timeout_seconds=120,
                input_schema={"transcript_id": "str", "target_duration": "int"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="render_video_composition",
                description="Reframes video to 9:16 vertical and burns styled Tamil/English captions.",
                permission_level="SYSTEM",
                is_idempotent=True,
                timeout_seconds=600,
                input_schema={"clip_id": "str", "aspect_ratio": "str", "burn_captions": "bool"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="stage_for_approval",
                description="Stages rendered video version and metadata into owner approval queue.",
                permission_level="SYSTEM",
                is_idempotent=True,
                timeout_seconds=30,
                input_schema={"video_version_id": "str"}
            )
        )
        self.register(
            CreatorToolDefinition(
                name="package_manual_export",
                description="Prepares standalone ZIP package with MP4, manifest, and subtitles for manual upload.",
                permission_level="OWNER",
                is_idempotent=True,
                timeout_seconds=60,
                input_schema={"video_version_id": "str"}
            )
        )

    def register(self, tool: CreatorToolDefinition):
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional[CreatorToolDefinition]:
        return self._tools.get(name)

    def is_allowlisted(self, name: str) -> bool:
        return name in self._tools

    def list_tools(self) -> List[CreatorToolDefinition]:
        return list(self._tools.values())
