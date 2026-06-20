import type { StreamEvent } from "./types";

export interface DemoScenario {
  id: string;
  title: string;
  description: string;
  sampleInput: string;
  file: { name: string; type: string; size: number }; // fake file chip
  events: StreamEvent[];
}

// ---- Primary mock --------------------------------------------------------
// Used for any free-typed message when the backend is offline.
// Neutral — no task bias.
export const genericEvents: StreamEvent[] = [
  { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 30 },
  { type: "trace", step: "prompt_injection_scan", status: "done", message: "No injection detected", durationMs: 120 },
  { type: "trace", step: "agent_workflow", status: "running", message: "Thinking..." },
  { type: "partial", content: "This is **mock mode** — no backend is connected.\n\n" },
  { type: "partial", content: "Wire `POST /api/run` to stream real events. See `lib/api.ts`." },
  { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 800 },
  { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 40 },
  {
    type: "evaluation",
    data: {
      input_parsed: true,
      prompt_injection_checked: true,
      output_schema_valid: true,
      confidence_score: 0.9,
      human_review_needed: false,
    },
  },
  { type: "done" },
];

// ---- Developer samples ---------------------------------------------------
// These exist for local testing and renderer verification only.
// They are NOT shown as primary tabs in the UI.
// Access via the "Developer samples" menu in the composer toolbar.

const baseTrace: StreamEvent[] = [
  { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 40 },
  { type: "trace", step: "files_uploaded", status: "done", message: "1 file attached", durationMs: 22 },
  { type: "trace", step: "file_extraction", status: "running", message: "Extracting uploaded files..." },
  { type: "trace", step: "file_extraction", status: "done", message: "Extraction complete", durationMs: 1300 },
  { type: "trace", step: "prompt_injection_scan", status: "done", message: "No injection detected", durationMs: 180, details: "Scanned extracted text + filenames against heuristic ruleset." },
  { type: "trace", step: "agent_workflow", status: "running", message: "Planning agent steps..." },
];

const marketingTrace: StreamEvent[] = [
  { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 30 },
  { type: "trace", step: "prompt_injection_scan", status: "done", message: "No injection detected", durationMs: 120 },
  { type: "trace", step: "planning", status: "done", message: "Planned agent workflow", label: "Planner" },
];

export const DEV_SAMPLES: DemoScenario[] = [
  {
    id: "ci_full_run",
    title: "Customer intelligence run",
    description: "Full pipeline: segments, predictions, campaign recommendation, dashboard.",
    sampleInput: "Analyze our customers and recommend the best skincare campaign.",
    file: { name: "customers.csv", type: "text/csv", size: 184_320 },
    events: [
      ...marketingTrace,
      { type: "trace", step: "data_ingestion", status: "done", message: "Imported & validated 600 records", durationMs: 900, label: "Data Ingestion & Cleaning" },
      { type: "artifact", artifact_type: "data_quality", data: {
        title: "Data Quality Report — customers.csv", total_rows: 600, total_columns: 24,
        quality_score: 0.93, duplicate_count: 2, invalid_email_count: 3, invalid_age_count: 1, outlier_count: 7,
        issues: [
          { type: "duplicate_customers", severity: "error", message: "Duplicate customer records", count: 2 },
          { type: "missing_values", severity: "warning", message: "Records with missing/blank values", count: 9 },
          { type: "outliers", severity: "info", message: "Outlier values detected (IQR rule)", count: 7 },
        ],
      } },
      { type: "trace", step: "customer_profiling", status: "done", message: "RFM / CLV computed", durationMs: 700, label: "Customer Profiling" },
      { type: "trace", step: "segmentation", status: "done", message: "6 segments found", durationMs: 1100, label: "Segmentation" },
      { type: "artifact", artifact_type: "segments", data: {
        title: "Customer Segments", silhouette: 0.41, k: 6,
        distribution: { "VIP Customers": 58, "Frequent Buyers": 120, "At Risk": 96, "New Customers": 84, "Price Sensitive": 142, "Inactive Customers": 100 },
        segments: [
          { name: "Price Sensitive", size: 142, confidence: 0.78, avg_clv: 180.5 },
          { name: "Frequent Buyers", size: 120, confidence: 0.84, avg_clv: 420.0 },
          { name: "Inactive Customers", size: 100, confidence: 0.66, avg_clv: 90.2 },
          { name: "At Risk", size: 96, confidence: 0.71, avg_clv: 240.1 },
          { name: "New Customers", size: 84, confidence: 0.69, avg_clv: 60.4 },
          { name: "VIP Customers", size: 58, confidence: 0.91, avg_clv: 980.7 },
        ],
      } },
      { type: "trace", step: "prediction", status: "done", message: "Models trained", durationMs: 2200, label: "Predictive Modeling" },
      { type: "artifact", artifact_type: "predictions", data: {
        title: "Predictive Model Results",
        summary: { avg_purchase_probability: 0.42, avg_churn_risk: 0.28, high_churn_customers: 73, expected_total_revenue: 184230.5 },
        top_features: { recency_days: 0.31, frequency: 0.22, monetary: 0.18, interpurchase_days: 0.12, email_opens: 0.08, avg_order_value: 0.05 },
        at_risk_customers: [
          { external_id: "CUST-10042", churn_risk: 0.92, purchase_probability: 0.11, expected_revenue: 45.2 },
          { external_id: "CUST-10118", churn_risk: 0.88, purchase_probability: 0.14, expected_revenue: 60.0 },
        ],
      } },
      { type: "artifact", artifact_type: "campaign_recommendation", data: {
        title: "Recommended Campaign", segment: "Frequent Buyers",
        audience: "Frequent Buyers (120 customers)", audience_size: 120, product: "Skincare",
        channel: "email", best_weekday: "Tuesday", best_hour: 19, best_month: "September",
        expected_conversion: 0.061, expected_revenue: 1320.5, expected_cost: 24.0, expected_roi: 2.4,
        confidence: 0.94, requires_human_review: true,
        reasoning: "Frequent Buyers reorder skincare roughly every 42 days and engage most on Tuesday evenings. A reminder email timed 5-7 days before the predicted reorder date is expected to lift repeat purchases at low cost. A human should approve the budget before launch.",
      } },
      { type: "artifact", artifact_type: "dashboard", data: {
        title: "Executive Dashboard",
        kpis: { customers: 600, total_revenue: 184230.5, avg_clv: 312.4, avg_health_score: 58.2, high_churn_customers: 73, repeat_rate: 0.71 },
        segment_distribution: { "VIP Customers": 58, "Frequent Buyers": 120, "At Risk": 96, "New Customers": 84, "Price Sensitive": 142, "Inactive Customers": 100 },
        monthly_revenue: { "1": 14200, "2": 13800, "3": 15600, "4": 14900, "5": 16100, "6": 15200 },
        forecast: [
          { date: "2026-06-07", forecast: 3800, lower: 3200, upper: 4400 },
          { date: "2026-06-14", forecast: 4100, lower: 3500, upper: 4700 },
          { date: "2026-06-21", forecast: 4300, lower: 3700, upper: 4900 },
        ],
        executive_summary: "The base of 600 customers carries an average CLV of €312 and a health score of 58/100. 73 customers are at elevated churn risk and represent the clearest retention opportunity. Well-timed campaigns to Frequent Buyers and VIPs are expected to lift repeat purchases. All budget decisions require human approval.",
      } },
      { type: "trace", step: "human_review", status: "warning", message: "Campaign requires human approval before launch" },
      { type: "human_review", required: true, reason: "A recommended campaign was generated. Approve before any budget is committed." },
      { type: "evaluation", data: {
        input_parsed: true, files_processed: true, prompt_injection_checked: true,
        output_schema_valid: true, edge_cases_checked: true, confidence_score: 0.88,
        human_review_needed: true,
        warnings: ["Campaign recommendation requires human approval before launch."],
      } },
      { type: "done" },
    ],
  },
  {
    id: "ci_uplift",
    title: "Campaign uplift",
    description: "Measure revenue uplift and ROI after a campaign.",
    sampleInput: "Measure the uplift and ROI of our last skincare campaign.",
    file: { name: "campaign_results.csv", type: "text/csv", size: 42_000 },
    events: [
      ...marketingTrace,
      { type: "trace", step: "campaign_evaluation", status: "done", message: "Uplift computed", durationMs: 600, label: "Campaign Evaluation" },
      { type: "artifact", artifact_type: "uplift_report", data: {
        title: "Campaign Uplift — Skincare Reorder Reminder", campaign: "Skincare Reorder Reminder",
        sales_before: 14200, sales_after: 17050, revenue_uplift: 2850, uplift_pct: 20.07,
        conversion_rate: 0.058, click_through_rate: 0.091, open_rate: 0.34,
        cac: 4.6, roas: 11.3, incremental_revenue: 2850, incremental_profit: 640, roi: 0.43,
        p_value: 0.018, significant: true,
      } },
      { type: "evaluation", data: {
        input_parsed: true, files_processed: true, prompt_injection_checked: true,
        output_schema_valid: true, edge_cases_checked: true, confidence_score: 0.8,
        human_review_needed: false,
      } },
      { type: "done" },
    ],
  },
  {
    id: "invoice",
    title: "Invoice routing",
    description: "Split an invoice across teams with confidence + human review.",
    sampleInput: "Route this invoice's line items to the correct teams and flag anything uncertain.",
    file: { name: "invoice-INV-123.pdf", type: "application/pdf", size: 184_320 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Analyzing invoice line items..." },
      { type: "partial", content: "\nMatching each line item to a team..." },
      { type: "trace", step: "tool_execution", status: "done", message: "Team allocation model run", durationMs: 900 },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 2400 },
      { type: "trace", step: "output_validation", status: "warning", message: "1 low-confidence item flagged", durationMs: 60 },
      {
        type: "artifact",
        artifact_type: "invoice",
        data: {
          invoice_id: "INV-123",
          vendor: "Example GmbH",
          total_amount: 1250,
          currency: "EUR",
          assignments: [
            { line_item: "AWS Cloud Subscription", team: "Engineering", amount: 800, confidence: 0.94, reason: "Cloud infrastructure cost" },
            { line_item: "Figma seats", team: "Design", amount: 250, confidence: 0.88, reason: "Design tooling" },
            { line_item: "Misc consulting", team: "Operations", amount: 200, confidence: 0.41, reason: "Ambiguous description" },
          ],
          team_totals: { Engineering: 800, Design: 250, Operations: 200 },
          requires_human_review: true,
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: true,
          confidence_score: 0.74, human_review_needed: true,
          warnings: ["'Misc consulting' assigned with low confidence (0.41)"],
        },
      },
      { type: "trace", step: "human_review", status: "warning", message: "Awaiting human approval" },
      { type: "done" },
    ],
  },
  {
    id: "cv",
    title: "CV screening",
    description: "Summarize a candidate and score role fit.",
    sampleInput: "Screen this CV for a Senior Backend Engineer role and summarize fit.",
    file: { name: "candidate-jane-doe.pdf", type: "application/pdf", size: 96_500 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Reading candidate experience..." },
      { type: "partial", content: "\nScoring against role requirements..." },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 2100 },
      { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 50 },
      {
        type: "artifact",
        artifact_type: "candidate",
        data: {
          name: "Jane Doe", role: "Senior Backend Engineer",
          summary: "8 years building distributed systems in Python and Go. Led payments platform serving 4M users.",
          match_score: 0.86,
          strengths: ["Distributed systems", "Mentorship", "On-call ownership"],
          concerns: ["No Kubernetes experience listed"],
          skills: ["Python", "Go", "PostgreSQL", "gRPC", "AWS"],
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: true,
          confidence_score: 0.86, human_review_needed: false,
        },
      },
      { type: "done" },
    ],
  },
  {
    id: "video",
    title: "Video generation plan",
    description: "Produce a scene-by-scene promo video plan.",
    sampleInput: "Create a 30-second product promo video plan with scenes and voiceover.",
    file: { name: "brand-guidelines.png", type: "image/png", size: 512_000 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Drafting scene breakdown..." },
      { type: "trace", step: "tool_execution", status: "done", message: "Storyboard generated", durationMs: 1500 },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 3000 },
      { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 45 },
      {
        type: "artifact",
        artifact_type: "video",
        data: {
          title: "Product Promo", status: "generated", video_url: "/sample-video.mp4",
          scenes: [
            { time_range: "0-8s", prompt: "Modern office scene, team collaborating around a screen", voiceover: "Meet the tool your team has been waiting for." },
            { time_range: "8-20s", prompt: "Close-up of dashboard UI animating", voiceover: "Everything in one place, beautifully fast." },
            { time_range: "20-30s", prompt: "Logo reveal on gradient background", voiceover: "Get started today." },
          ],
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: false,
          confidence_score: 0.79, human_review_needed: true,
          warnings: ["Video asset is a placeholder until render backend is connected"],
        },
      },
      { type: "trace", step: "human_review", status: "warning", message: "Awaiting human approval" },
      { type: "done" },
    ],
  },
];

// Yields events with small delays, mimicking a live stream.
export async function* mockEventStream(events: StreamEvent[]): AsyncGenerator<StreamEvent> {
  for (const e of events) {
    await new Promise((r) => setTimeout(r, e.type === "partial" ? 220 : 360));
    yield e;
  }
}
