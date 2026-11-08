export type LanguageMode = "ta" | "en" | "ta-en" | "unknown";

export type ProjectType = "ORIGINAL_CREATION" | "LONG_TO_SHORTS";

export type ProjectStatus = "DRAFT" | "PROCESSING" | "NEEDS_REVIEW" | "APPROVED" | "PUBLISHED" | "ARCHIVED";

export interface ProjectSettings {
  target_duration_seconds: number;
  target_aspect_ratio: string;
  caption_style: string;
  burned_captions: boolean;
  auto_render_candidates: boolean;
  custom_instructions?: string;
}

export interface Project {
  id: string;
  name: string;
  description?: string;
  project_type: ProjectType;
  status: ProjectStatus;
  language: string;
  created_at: string;
  updated_at: string;
  settings?: ProjectSettings;
}

export interface ValidatedIntent {
  category: string;
  raw_prompt: string;
  detected_language: LanguageMode;
  target_duration_seconds: number;
  project_type?: ProjectType;
  extracted_topic?: string;
  clarification_needed?: string;
  confidence: number;
}

export interface PlanStep {
  id: string;
  name: string;
  tool_name: string;
  parameters: Record<string, unknown>;
  dependencies: string[];
  status: string;
  assigned_provider?: string;
  estimated_cost: number;
  error_message?: string;
  output_artifact_ref?: string;
}

export interface TaskPlan {
  plan_id: string;
  intent: ValidatedIntent;
  steps: PlanStep[];
  status: string;
  created_at: string;
  total_estimated_cost: number;
}

export interface CreatorCommandResponse {
  trace_id: string;
  intent: ValidatedIntent;
  plan?: TaskPlan;
  status: string;
  message: string;
  is_configured: boolean;
  missing_configurations: string[];
}

export interface ProviderStatus {
  name: string;
  capability: string;
  is_configured: boolean;
  model_id?: string;
  status_label: string;
  missing_fields: string[];
  error_details?: string;
}

export interface SystemHealth {
  status: "HEALTHY" | "DEGRADED" | "DOWN";
  app_name: string;
  version: string;
  environment: string;
  services: {
    database: { status: string; error?: string };
    ffmpeg: { status: string; binary?: string };
    temporal: { status: string; address?: string };
    storage: { status: string; path?: string };
  };
}


export type ApprovalStatus =
  | "DRAFT"
  | "AWAITING_REVIEW"
  | "NEEDS_REVISION"
  | "APPROVED"
  | "SCHEDULED"
  | "EXPORT_READY"
  | "PUBLISHED_MANUALLY"
  | "PUBLISHED_VIA_API"
  | "REJECTED"
  | "CANCELLED";

export interface ApprovalQueueItem {
  id: string;
  project_id: string;
  project_name?: string;
  render_version_id: string;
  title: string;
  description?: string;
  hashtags?: string[];
  language: string;
  category: string;
  destination_platforms: string[];
  status: ApprovalStatus;
  publishing_mode: string;
  is_invalidated: boolean;
  invalidation_reason?: string;
  rejection_feedback?: string;
  media_sha256: string;
  metadata_version: number;
  duration_seconds: number;
  aspect_ratio: string;
  critic_score?: number;
  has_export_package: boolean;
  scheduled_at?: string;
  scheduled_timezone: string;
  approved_at?: string;
  approval_token?: string;
  created_at: string;
}

export interface ApprovalCounts {
  awaiting_review: number;
  needs_revision: number;
  approved: number;
  scheduled: number;
  export_ready: number;
  published_manually: number;
  rejected: number;
  total: number;
}
