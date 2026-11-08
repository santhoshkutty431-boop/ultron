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
