"use client";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CalendarClock, CheckCircle2, TrendingUp } from "lucide-react";
import type {
  CampaignRecommendationArtifact,
  DashboardArtifact,
  DataQualityArtifact,
  ForecastArtifact,
  PredictionsArtifact,
  SegmentsArtifact,
  UpliftReportArtifact,
} from "@/lib/types";
import { Badge } from "./ui/badge";
import { Markdown } from "./Markdown";

const PALETTE = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
  "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#6366f1"];

function eur(n: number | null | undefined): string {
  if (n == null) return "—";
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency", currency: "EUR", maximumFractionDigits: 0,
    }).format(n);
  } catch {
    return `€${n}`;
  }
}

function pct(n: number | null | undefined): string {
  return n == null ? "—" : `${(n * 100).toFixed(1)}%`;
}

function tone(c: number) {
  return c >= 0.8 ? "success" : c >= 0.6 ? "warning" : "error";
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-border bg-bg p-2.5">
      <div className="text-[10px] uppercase tracking-wide text-muted">{label}</div>
      <div className="text-base font-semibold tabular-nums">{value}</div>
      {hint && <div className="text-[10px] text-muted">{hint}</div>}
    </div>
  );
}

function ChartFrame({ children, height = 180 }: { children: React.ReactElement; height?: number }) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

const axisProps = { stroke: "currentColor", tick: { fontSize: 10 }, opacity: 0.6 } as const;

// ---------------------------------------------------------------------------
// Data Quality
// ---------------------------------------------------------------------------
export function DataQualityCard({ a }: { a: DataQualityArtifact }) {
  const score = a.quality_score ?? 0;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={tone(score)}>Quality {(score * 100).toFixed(0)}%</Badge>
        <Badge tone="muted">{a.total_rows} rows</Badge>
        <Badge tone="muted">{a.total_columns} cols</Badge>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <Stat label="Duplicates" value={String(a.duplicate_count ?? 0)} />
        <Stat label="Invalid email" value={String(a.invalid_email_count ?? 0)} />
        <Stat label="Invalid age" value={String(a.invalid_age_count ?? 0)} />
        <Stat label="Outliers" value={String(a.outlier_count ?? 0)} />
      </div>
      {a.issues && a.issues.length > 0 && (
        <ul className="space-y-1.5">
          {a.issues.map((it, i) => (
            <li key={i} className="flex items-start gap-2 text-xs">
              <Badge tone={it.severity === "error" ? "error" : it.severity === "warning" ? "warning" : "muted"}>
                {it.severity}
              </Badge>
              <span>{it.message}{it.count != null ? ` (${it.count})` : ""}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Segments
// ---------------------------------------------------------------------------
export function SegmentsCard({ a }: { a: SegmentsArtifact }) {
  const data = Object.entries(a.distribution || {}).map(([name, value]) => ({ name, value }));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent">{data.length} segments</Badge>
        {a.silhouette != null && <Badge tone="muted">silhouette {a.silhouette}</Badge>}
      </div>
      <ChartFrame height={200}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70} label>
            {data.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
          </Pie>
          <Tooltip />
        </PieChart>
      </ChartFrame>
      <div className="space-y-1.5">
        {(a.segments || []).map((s, i) => (
          <div key={i} className="flex items-center justify-between rounded-lg border border-border bg-bg px-2.5 py-1.5 text-xs">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
              <span className="font-medium">{s.name}</span>
              <span className="text-muted">{s.size} customers</span>
            </div>
            <Badge tone={tone(s.confidence)}>{(s.confidence * 100).toFixed(0)}%</Badge>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Predictions
// ---------------------------------------------------------------------------
export function PredictionsCard({ a }: { a: PredictionsArtifact }) {
  const summary = (a.summary ?? {}) as Record<string, any>;
  const feats = Object.entries(a.top_features || {})
    .sort((x, y) => (y[1] as number) - (x[1] as number))
    .slice(0, 8)
    .map(([name, value]) => ({ name, value: Number(value) }));
  const rows = a.at_risk_customers || [];
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        <Stat label="Avg purchase prob" value={pct(summary.avg_purchase_probability)} />
        <Stat label="Avg churn risk" value={pct(summary.avg_churn_risk)} />
        <Stat label="High-churn" value={String(summary.high_churn_customers ?? "—")} />
      </div>
      {feats.length > 0 && (
        <>
          <div className="text-[11px] uppercase tracking-wide text-muted">Top drivers (SHAP)</div>
          <ChartFrame height={Math.max(120, feats.length * 22)}>
            <BarChart data={feats} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" {...axisProps} hide />
              <YAxis type="category" dataKey="name" width={120} {...axisProps} />
              <Tooltip />
              <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                {feats.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
              </Bar>
            </BarChart>
          </ChartFrame>
        </>
      )}
      {rows.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-xs">
            <thead className="bg-bg text-muted">
              <tr>
                <th className="px-2 py-1.5 text-left">Customer</th>
                <th className="px-2 py-1.5 text-right">Churn</th>
                <th className="px-2 py-1.5 text-right">Purchase</th>
                <th className="px-2 py-1.5 text-right">Exp. revenue</th>
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, 8).map((r: any, i) => (
                <tr key={i} className="border-t border-border">
                  <td className="px-2 py-1.5">{r.external_id}</td>
                  <td className="px-2 py-1.5 text-right">
                    <Badge tone={tone(1 - (r.churn_risk ?? 0))}>{pct(r.churn_risk)}</Badge>
                  </td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{pct(r.purchase_probability)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{eur(r.expected_revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Forecast
// ---------------------------------------------------------------------------
export function ForecastCard({ a }: { a: ForecastArtifact }) {
  const data = (a.points || []).map((p) => ({ ...p }));
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent"><TrendingUp size={11} /> {a.method ?? "forecast"}</Badge>
        {a.forecast_total_revenue != null && (
          <Badge tone="muted">next {a.horizon_days}d ≈ {eur(a.forecast_total_revenue)}</Badge>
        )}
      </div>
      <ChartFrame height={200}>
        <AreaChart data={data}>
          <defs>
            <linearGradient id="fc" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#2563eb" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#2563eb" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
          <XAxis dataKey="date" {...axisProps} minTickGap={24} />
          <YAxis {...axisProps} />
          <Tooltip />
          <Area dataKey="upper" stroke="none" fill="#2563eb" fillOpacity={0.08} />
          <Area dataKey="forecast" stroke="#2563eb" fill="url(#fc)" strokeWidth={2} />
        </AreaChart>
      </ChartFrame>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Campaign Recommendation
// ---------------------------------------------------------------------------
export function CampaignRecommendationCard({ a }: { a: CampaignRecommendationArtifact }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent">{a.channel}</Badge>
        <Badge tone={tone(a.confidence)}>{(a.confidence * 100).toFixed(0)}% confidence</Badge>
        {a.requires_human_review && (
          <Badge tone="warning"><AlertTriangle size={11} /> Approval required</Badge>
        )}
      </div>
      <div className="rounded-lg border border-border bg-bg p-3 space-y-1 text-sm">
        <div><span className="text-muted">Audience:</span> <strong>{a.audience}</strong></div>
        <div><span className="text-muted">Product focus:</span> <strong>{a.product}</strong></div>
        <div className="flex items-center gap-1.5">
          <CalendarClock size={13} className="text-accent" />
          <span><strong>{a.best_weekday}</strong> at <strong>{a.best_hour}:30</strong> · best month {a.best_month}</span>
        </div>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <Stat label="Exp. conversion" value={pct(a.expected_conversion)} />
        <Stat label="Exp. revenue" value={eur(a.expected_revenue)} />
        <Stat label="Est. cost" value={eur(a.expected_cost)} />
        <Stat label="Exp. ROI" value={`${a.expected_roi}x`} />
      </div>
      {a.reasoning && (
        <div className="rounded-lg border border-border bg-bg p-3 text-xs text-muted">
          <div className="mb-1 text-[10px] uppercase tracking-wide">AI reasoning</div>
          {a.reasoning}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Uplift report
// ---------------------------------------------------------------------------
export function UpliftReportCard({ a }: { a: UpliftReportArtifact }) {
  const data = [
    { name: "Before", revenue: a.sales_before },
    { name: "After", revenue: a.sales_after },
  ];
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {a.campaign && <Badge tone="muted">{a.campaign}</Badge>}
        <Badge tone={a.revenue_uplift >= 0 ? "success" : "error"}>
          {a.uplift_pct != null ? `${a.uplift_pct > 0 ? "+" : ""}${a.uplift_pct}%` : "uplift"}
        </Badge>
        <Badge tone={a.significant ? "success" : "warning"}>
          {a.significant ? <CheckCircle2 size={11} /> : <AlertTriangle size={11} />}
          {a.significant ? "Significant" : "Not significant"}
          {a.p_value != null ? ` (p=${a.p_value})` : ""}
        </Badge>
      </div>
      <ChartFrame height={150}>
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
          <XAxis dataKey="name" {...axisProps} />
          <YAxis {...axisProps} />
          <Tooltip />
          <Bar dataKey="revenue" radius={[4, 4, 0, 0]}>
            <Cell fill="#94a3b8" />
            <Cell fill="#2563eb" />
          </Bar>
        </BarChart>
      </ChartFrame>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        <Stat label="Incremental rev" value={eur(a.incremental_revenue)} />
        <Stat label="Incremental profit" value={eur(a.incremental_profit)} />
        <Stat label="ROAS" value={`${a.roas}x`} />
        <Stat label="ROI" value={`${(a.roi * 100).toFixed(0)}%`} />
        <Stat label="Conversion" value={pct(a.conversion_rate)} />
        <Stat label="CTR" value={pct(a.click_through_rate)} />
        <Stat label="Open rate" value={pct(a.open_rate)} />
        <Stat label="CAC" value={eur(a.cac)} />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Executive dashboard
// ---------------------------------------------------------------------------
export function DashboardCard({ a }: { a: DashboardArtifact }) {
  const k = a.kpis || {};
  const segData = Object.entries(a.segment_distribution || {}).map(([name, value]) => ({ name, value }));
  const monthly = Object.entries(a.monthly_revenue || {}).map(([m, v]) => ({ month: m, revenue: v }));
  const fc = a.forecast || [];
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        <Stat label="Customers" value={String(k.customers ?? "—")} />
        <Stat label="Total revenue" value={eur(k.total_revenue as number)} />
        <Stat label="Avg CLV" value={eur(k.avg_clv as number)} />
        <Stat label="Avg health" value={k.avg_health_score != null ? `${k.avg_health_score}/100` : "—"} />
        <Stat label="High churn" value={String(k.high_churn_customers ?? "—")} />
        <Stat label="Repeat rate" value={k.repeat_rate != null ? pct(k.repeat_rate as number) : "—"} />
      </div>

      {segData.length > 0 && (
        <>
          <div className="text-[11px] uppercase tracking-wide text-muted">Segments</div>
          <ChartFrame height={170}>
            <BarChart data={segData} margin={{ bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
              <XAxis dataKey="name" {...axisProps} hide />
              <YAxis {...axisProps} />
              <Tooltip />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {segData.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
              </Bar>
            </BarChart>
          </ChartFrame>
        </>
      )}

      {monthly.length > 0 && (
        <>
          <div className="text-[11px] uppercase tracking-wide text-muted">Monthly revenue</div>
          <ChartFrame height={150}>
            <LineChart data={monthly}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
              <XAxis dataKey="month" {...axisProps} />
              <YAxis {...axisProps} />
              <Tooltip />
              <Line dataKey="revenue" stroke="#10b981" strokeWidth={2} dot={false} />
            </LineChart>
          </ChartFrame>
        </>
      )}

      {fc.length > 0 && (
        <>
          <div className="text-[11px] uppercase tracking-wide text-muted">Revenue forecast</div>
          <ChartFrame height={150}>
            <AreaChart data={fc}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
              <XAxis dataKey="date" {...axisProps} minTickGap={24} />
              <YAxis {...axisProps} />
              <Tooltip />
              <Area dataKey="forecast" stroke="#2563eb" fill="#2563eb" fillOpacity={0.15} strokeWidth={2} />
            </AreaChart>
          </ChartFrame>
        </>
      )}

      {a.executive_summary && (
        <div className="rounded-lg border border-border bg-bg p-3 text-xs">
          <div className="mb-1 text-[10px] uppercase tracking-wide text-muted">Executive summary</div>
          <Markdown>{a.executive_summary}</Markdown>
        </div>
      )}
    </div>
  );
}
