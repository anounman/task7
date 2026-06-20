// Shared contract between UI and backend. Keep in sync with Flask/FastAPI side.

export type Role = "user" | "assistant";

export interface Message {
  id: string;
  role: Role;
  content: string;
}

export type TraceStatus = "pending" | "running" | "done" | "warning" | "error";

export interface TraceStep {
  step: string; // machine id, e.g. "file_extraction"
  label?: string; // human label; falls back to prettified step
  status: TraceStatus;
  message?: string;
  durationMs?: number;
  details?: string;
}

// ---- Artifacts -----------------------------------------------------------
// Discriminated union by `artifact_type`. Add new product artifacts here.

export interface InvoiceAssignment {
  line_item: string;
  team: string;
  amount: number;
  confidence: number;
  reason: string;
}
export interface InvoiceArtifact {
  artifact_type: "invoice";
  invoice_id: string;
  vendor: string;
  total_amount: number;
  currency: string;
  assignments: InvoiceAssignment[];
  team_totals: Record<string, number>;
  requires_human_review: boolean;
}

export interface CandidateArtifact {
  artifact_type: "candidate";
  name: string;
  role?: string;
  summary: string;
  match_score?: number;
  strengths?: string[];
  concerns?: string[];
  skills?: string[];
}

export interface VideoScene {
  time_range: string;
  prompt: string;
  voiceover?: string;
}
export interface VideoArtifact {
  artifact_type: "video";
  title: string;
  status: string;
  video_url: string;
  scenes: VideoScene[];
}

export interface TableArtifact {
  artifact_type: "table";
  title?: string;
  columns: string[];
  rows: (string | number)[][];
}

export interface MarkdownArtifact {
  artifact_type: "markdown" | "text";
  title?: string;
  content: string;
}

export interface ImageArtifact {
  artifact_type: "image";
  title?: string;
  url: string;
}

export interface JsonArtifact {
  artifact_type: "json";
  title?: string;
  data: unknown;
}

// ---- Marketing Intelligence artifacts (Dr. Theiss CDP) -------------------

export interface DataQualityArtifact {
  artifact_type: "data_quality";
  title?: string;
  total_rows: number;
  total_columns: number;
  quality_score: number;
  duplicate_count?: number;
  invalid_email_count?: number;
  invalid_age_count?: number;
  outlier_count?: number;
  missing_by_column?: Record<string, number>;
  outliers_by_column?: Record<string, number>;
  issues?: { type: string; severity: string; message: string; count?: number }[];
  cleaning_actions?: Record<string, unknown>;
}

export interface SegmentRow {
  name: string;
  size: number;
  avg_clv?: number;
  avg_recency_days?: number;
  avg_frequency?: number;
  confidence: number;
}
export interface SegmentsArtifact {
  artifact_type: "segments";
  title?: string;
  segments: SegmentRow[];
  distribution: Record<string, number>;
  silhouette?: number;
  k?: number;
}

export interface PredictionsArtifact {
  artifact_type: "predictions";
  title?: string;
  summary?: Record<string, unknown>;
  metrics?: Record<string, unknown>;
  top_features?: Record<string, number>;
  at_risk_customers?: Record<string, unknown>[];
}

export interface ForecastPoint {
  date: string;
  forecast: number;
  lower: number;
  upper: number;
}
export interface ForecastArtifact {
  artifact_type: "forecast";
  title?: string;
  method?: string;
  horizon_days?: number;
  points: ForecastPoint[];
  forecast_total_revenue?: number;
}

export interface CampaignRecommendationArtifact {
  artifact_type: "campaign_recommendation";
  title?: string;
  segment: string;
  audience: string;
  audience_size?: number;
  product: string;
  channel: string;
  best_weekday: string;
  best_hour: number;
  best_month: string;
  expected_conversion: number;
  expected_revenue: number;
  expected_cost?: number;
  expected_roi: number;
  confidence: number;
  reasoning?: string;
  requires_human_review?: boolean;
  schedule?: { scheduled_for?: string };
}

export interface UpliftReportArtifact {
  artifact_type: "uplift_report";
  title?: string;
  campaign?: string;
  sales_before: number;
  sales_after: number;
  revenue_uplift: number;
  uplift_pct?: number;
  conversion_rate: number;
  click_through_rate: number;
  open_rate: number;
  cac: number;
  roas: number;
  incremental_revenue: number;
  incremental_profit: number;
  roi: number;
  p_value?: number | null;
  significant: boolean;
}

export interface DashboardArtifact {
  artifact_type: "dashboard";
  title?: string;
  kpis: Record<string, number | null>;
  segment_distribution: Record<string, number>;
  preferred_categories?: Record<string, number>;
  monthly_revenue?: Record<string, number>;
  country_revenue?: Record<string, number>;
  forecast?: ForecastPoint[];
  executive_summary?: string;
}

export interface InsightsArtifact {
  artifact_type: "insights";
  title?: string;
  content: string;
}

// Fallback for anything not modeled above.
export interface GenericArtifact {
  artifact_type: string;
  title?: string;
  data?: unknown;
  [k: string]: unknown;
}

export type Artifact =
  | InvoiceArtifact
  | CandidateArtifact
  | VideoArtifact
  | TableArtifact
  | MarkdownArtifact
  | ImageArtifact
  | JsonArtifact
  | DataQualityArtifact
  | SegmentsArtifact
  | PredictionsArtifact
  | ForecastArtifact
  | CampaignRecommendationArtifact
  | UpliftReportArtifact
  | DashboardArtifact
  | InsightsArtifact
  | GenericArtifact;

// ---- Evaluation ----------------------------------------------------------
export interface Evaluation {
  input_parsed?: boolean;
  files_processed?: boolean;
  prompt_injection_checked?: boolean;
  output_schema_valid?: boolean;
  edge_cases_checked?: boolean;
  confidence_score?: number; // 0..1
  human_review_needed?: boolean;
  errors?: string[];
  warnings?: string[];
}

// ---- Stream events (NDJSON / SSE) ---------------------------------------
export type StreamEvent =
  | { type: "trace"; step: string; status: TraceStatus; message?: string; durationMs?: number; details?: string; label?: string }
  | { type: "partial"; content: string }
  | { type: "artifact"; artifact_type: string; data?: unknown; [k: string]: unknown }
  | { type: "evaluation"; data: Evaluation }
  | { type: "human_review"; required: boolean; reason?: string }
  | { type: "done" }
  | { type: "error"; message: string };

export type ReviewStatus = "none" | "approved" | "rejected" | "needs_review";
