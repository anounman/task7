"use client";
import { AlertTriangle } from "lucide-react";
import type {
  Artifact,
  InvoiceArtifact,
  CandidateArtifact,
  VideoArtifact,
  TableArtifact,
} from "@/lib/types";
import { Badge } from "./ui/badge";
import { Markdown } from "./Markdown";
import {
  CampaignRecommendationCard,
  DashboardCard,
  DataQualityCard,
  ForecastCard,
  PredictionsCard,
  SegmentsCard,
  UpliftReportCard,
} from "./MarketingArtifacts";

// Flexible renderer dispatched on artifact_type. Add product artifacts by
// adding a case + a small component. Unknown types fall back to JSON.
export function ArtifactRenderer({ artifact }: { artifact: Artifact }) {
  switch (artifact.artifact_type) {
    case "invoice":
      return <InvoiceCard a={artifact as InvoiceArtifact} />;
    case "candidate":
      return <CandidateCard a={artifact as CandidateArtifact} />;
    case "video":
      return <VideoCard a={artifact as VideoArtifact} />;
    case "table":
      return <TableCard a={artifact as TableArtifact} />;
    // ---- Customer Intelligence (Dr. Theiss CDP) ----
    case "data_quality":
      return <DataQualityCard a={artifact as any} />;
    case "segments":
      return <SegmentsCard a={artifact as any} />;
    case "predictions":
      return <PredictionsCard a={artifact as any} />;
    case "forecast":
      return <ForecastCard a={artifact as any} />;
    case "campaign_recommendation":
      return <CampaignRecommendationCard a={artifact as any} />;
    case "uplift_report":
      return <UpliftReportCard a={artifact as any} />;
    case "dashboard":
      return <DashboardCard a={artifact as any} />;
    case "insights":
    case "markdown":
    case "text":
      return <Markdown>{(artifact as any).content ?? ""}</Markdown>;
    case "image":
      return (
        <figure>
          <img src={(artifact as any).url} alt={(artifact as any).title ?? "image"} className="rounded-lg border border-border" />
          {(artifact as any).title && <figcaption className="mt-1 text-xs text-muted">{(artifact as any).title}</figcaption>}
        </figure>
      );
    default:
      return <JsonBlock title={(artifact as any).title} data={(artifact as any).data ?? artifact} />;
  }
}

function money(n: number, currency: string) {
  try {
    return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(n);
  } catch {
    return `${n} ${currency}`;
  }
}

function confTone(c: number) {
  return c >= 0.8 ? "success" : c >= 0.6 ? "warning" : "error";
}

function InvoiceCard({ a }: { a: InvoiceArtifact }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold">{a.vendor}</span>
        <Badge tone="muted">{a.invoice_id}</Badge>
        <Badge tone="accent">{money(a.total_amount, a.currency)}</Badge>
        {a.requires_human_review && (
          <Badge tone="warning">
            <AlertTriangle size={11} /> Review needed
          </Badge>
        )}
      </div>

      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-xs">
          <thead className="bg-bg text-muted">
            <tr>
              <Th>Line item</Th>
              <Th>Team</Th>
              <Th className="text-right">Amount</Th>
              <Th>Confidence</Th>
            </tr>
          </thead>
          <tbody>
            {a.assignments.map((x, i) => (
              <tr key={i} className="border-t border-border">
                <Td>
                  <div>{x.line_item}</div>
                  <div className="text-[10px] text-muted">{x.reason}</div>
                </Td>
                <Td>{x.team}</Td>
                <Td className="text-right tabular-nums">{money(x.amount, a.currency)}</Td>
                <Td>
                  <Badge tone={confTone(x.confidence)}>{(x.confidence * 100).toFixed(0)}%</Badge>
                </Td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap gap-2">
        {Object.entries(a.team_totals).map(([team, total]) => (
          <Badge key={team} tone="neutral">
            {team}: {money(total, a.currency)}
          </Badge>
        ))}
      </div>
    </div>
  );
}

function CandidateCard({ a }: { a: CandidateArtifact }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold">{a.name}</span>
        {a.role && <Badge tone="muted">{a.role}</Badge>}
        {a.match_score != null && (
          <Badge tone={confTone(a.match_score)}>{(a.match_score * 100).toFixed(0)}% fit</Badge>
        )}
      </div>
      <p className="text-sm text-muted">{a.summary}</p>
      {a.skills && (
        <div className="flex flex-wrap gap-1.5">
          {a.skills.map((s) => (
            <Badge key={s} tone="neutral">{s}</Badge>
          ))}
        </div>
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {a.strengths && <List title="Strengths" items={a.strengths} tone="success" />}
        {a.concerns && <List title="Concerns" items={a.concerns} tone="warning" />}
      </div>
    </div>
  );
}

function List({ title, items, tone }: { title: string; items: string[]; tone: "success" | "warning" }) {
  return (
    <div>
      <p className="text-[11px] uppercase tracking-wide text-muted mb-1">{title}</p>
      <ul className="space-y-1">
        {items.map((it, i) => (
          <li key={i} className="flex gap-1.5 text-xs">
            <span className={tone === "success" ? "text-emerald-400" : "text-amber-400"}>•</span>
            {it}
          </li>
        ))}
      </ul>
    </div>
  );
}

function VideoCard({ a }: { a: VideoArtifact }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold">{a.title}</span>
        <Badge tone="accent">{a.status}</Badge>
      </div>
      {/* Falls back to a placeholder card if the asset 404s. */}
      <video
        src={a.video_url}
        controls
        className="w-full rounded-lg border border-border bg-black"
        onError={(e) => ((e.currentTarget.style.display = "none"))}
      />
      <ol className="space-y-2">
        {a.scenes.map((s, i) => (
          <li key={i} className="rounded-lg border border-border bg-bg p-2.5">
            <div className="flex items-center gap-2">
              <Badge tone="muted">{s.time_range}</Badge>
            </div>
            <p className="mt-1 text-xs">{s.prompt}</p>
            {s.voiceover && <p className="mt-1 text-[11px] italic text-muted">“{s.voiceover}”</p>}
          </li>
        ))}
      </ol>
    </div>
  );
}

function TableCard({ a }: { a: TableArtifact }) {
  return (
    <div className="space-y-2">
      {a.title && <p className="text-sm font-semibold">{a.title}</p>}
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-xs">
          <thead className="bg-bg text-muted">
            <tr>{a.columns.map((c) => <Th key={c}>{c}</Th>)}</tr>
          </thead>
          <tbody>
            {a.rows.map((row, i) => (
              <tr key={i} className="border-t border-border">
                {row.map((cell, j) => <Td key={j}>{String(cell)}</Td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function JsonBlock({ title, data }: { title?: string; data: unknown }) {
  return (
    <div className="space-y-2">
      {title && <p className="text-sm font-semibold">{title}</p>}
      <pre className="overflow-x-auto rounded-lg border border-border bg-bg p-3 text-xs">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}

function Th({ children, className }: { children: React.ReactNode; className?: string }) {
  return <th className={`px-2.5 py-1.5 text-left font-semibold ${className ?? ""}`}>{children}</th>;
}
function Td({ children, className }: { children: React.ReactNode; className?: string }) {
  return <td className={`px-2.5 py-1.5 align-top ${className ?? ""}`}>{children}</td>;
}
