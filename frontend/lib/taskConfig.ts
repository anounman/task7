// ============================================================================
// TASK CONFIG — Customer Intelligence & Marketing Optimization Agent
// Adapted for Dr. Theiss Naturwaren GmbH.
// All task-specific labels, feature flags, and the endpoint live here.
// ============================================================================

export const TASK_CONFIG = {
  /** Displayed in the header and used as the browser <title>. */
  projectName: "Customer Intelligence & Marketing Optimization Agent",

  /** Model badge in the header. */
  modelLabel: "Gemini 2.5 Flash",

  /** Sent as `task_id` in the POST /api/run request. */
  taskId: "marketing_intelligence",

  /** Page title (context). projectName drives the <title> tag. */
  title: "Customer Intelligence Workspace",

  /** Empty-state subtitle in the chat area. Also used as <meta description>. */
  subtitle:
    "Upload customer data or describe a marketing goal. The agent profiles customers, segments them, predicts behavior, recommends campaigns with the best time to launch, and measures uplift — streaming every step.",

  /** Textarea placeholder in the composer. */
  placeholder:
    "e.g. Analyze this customer export and recommend the next skincare campaign…",

  /**
   * Pre-fills the composer when "Sample input" is clicked.
   * Empty string = button is hidden.
   */
  sampleInput:
    "Analyze our customers and recommend the best skincare reorder campaign, including the optimal day and time to launch.",

  /** Backend endpoint. Override with NEXT_PUBLIC_API_URL env var. */
  backendPath: "/api/run",

  // --------------------------------------------------------------------------
  // Feature flags — toggle panels on/off per task.
  // --------------------------------------------------------------------------
  features: {
    /** Show the agent trace panel. */
    showTracePanel: true,

    /** Show the artifact/result panel. */
    showArtifactPanel: true,

    /** Show the evaluation panel (quality / confidence checks). */
    showEvaluationPanel: true,

    /**
     * Human review controls. Hidden by default — the backend flags campaign
     * launch recommendations with `requires_human_review` / a `human_review`
     * event so a person always approves before any budget is committed.
     */
    showHumanReviewControls: false,

    /** Allow multiple files in the upload area. */
    allowMultipleFiles: true,

    /** Fall back to mock streaming when the backend is unreachable. */
    enableMockMode: true,
  },

  // --------------------------------------------------------------------------
  // Labels — override default empty-state / button text per task.
  // --------------------------------------------------------------------------
  labels: {
    runButton: "Run analysis",
    emptyArtifactText:
      "Insights, segments, predictions, and campaign recommendations appear here after the run.",
    emptyEvaluationText: "No evaluation yet.",
    emptyTraceText: "No activity yet.",
  },
};
