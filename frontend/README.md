# Agent Console — reusable AI agent UI shell

Task-agnostic ChatGPT-style frontend for FDE hackathon mini-products. Works
fully **without a backend** (mock streaming), then drops onto a Flask/FastAPI +
Gemini/LangGraph backend by wiring one env var.

## Run

```bash
npm install
npm run dev
# http://localhost:3000
```

Default screen is neutral — no task bias. Open the **Dev samples** menu in the
composer toolbar to load a full mock run (Invoice / CV / Video) with no backend.
Free-typed messages fall back to a generic mock.

## Adapt for a new task

**Edit one file: `lib/taskConfig.ts`**

```ts
export const TASK_CONFIG = {
  projectName: "My Company Agent",     // header + browser tab title
  modelLabel: "Gemini 2.5 Flash-Lite",
  taskId: "my_task",                   // sent as task_id to backend
  subtitle: "Describe the problem…",  // empty-state text
  placeholder: "Upload files or describe the request…",
  sampleInput: "",                     // pre-fills composer; empty = button hidden
  backendPath: "/api/run",
};
```

That's it for labels. Then set the backend URL and run:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000/api/run npm run dev
```

See `INSTRUCTIONS.md` for the full integration guide.

## Stack

Next.js 14 (App Router) · TypeScript · Tailwind CSS · Framer Motion · react-markdown.
shadcn-style primitives hand-rolled in `components/ui/` (no CLI). No DB, no auth,
no global state lib — plain `useState` in `ChatShell`.

## Connecting the real backend

Everything funnels through **`lib/api.ts` → `runAgent()`**. It POSTs multipart
form-data to `POST /api/run`:

| field     | value                   |
|-----------|-------------------------|
| `message` | user text               |
| `task_id` | from `TASK_CONFIG.taskId` |
| `files`   | uploaded files (repeat) |

Respond with **NDJSON** (one JSON object per line) or **SSE** (`data: {...}`):

```json
{ "type": "trace", "step": "file_extraction", "status": "running", "message": "Extracting..." }
{ "type": "trace", "step": "file_extraction", "status": "done", "durationMs": 1300 }
{ "type": "partial", "content": "Analyzing..." }
{ "type": "artifact", "artifact_type": "generic", "data": { ... } }
{ "type": "evaluation", "data": { ... } }
{ "type": "human_review", "required": true, "reason": "Low confidence result" }
{ "type": "done" }
{ "type": "error", "message": "..." }
```

`evaluation` and `human_review` are **optional** — omit them if the task doesn't need them. The UI only shows those panels when the events arrive (or feature flags are set).

**The `done` event is required.** The UI treats a stream that closes without it as an error. Never omit it.

If the backend is unreachable or returns non-OK, `runAgent` falls back to mock events when `features.enableMockMode: true` (the default). **The fallback is visible**: the trace panel shows a `mock_fallback` warning step and the assistant message opens with a mock-mode notice. Demos never silently fake success.

### Env vars

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000/api/run  # default: /api/run
NEXT_PUBLIC_USE_MOCK=1                              # force mock mode
```

## Where to edit during the hackathon

| Want to…                         | Edit                                              |
|----------------------------------|---------------------------------------------------|
| Rename project / change labels   | `lib/taskConfig.ts` — **start here**              |
| Re-theme colors                  | `app/globals.css` (CSS vars only)                 |
| Add a new artifact type          | `components/ArtifactRenderer.tsx` + `lib/types.ts`|
| Add / change dev sample scenarios| `lib/mockEvents.ts` → `DEV_SAMPLES`               |
| Tweak workflow steps shown       | backend `trace` events — UI renders anything      |
| Change evaluation checks         | `components/EvaluationPanel.tsx` → `CHECKS` array |

## File map

```
lib/taskConfig.ts          TASK CONFIG — edit per hackathon task
app/layout.tsx             derives <title> + <meta> from taskConfig
app/page.tsx               mounts ChatShell
components/ChatShell.tsx   orchestrator: state + streaming + layout
  MessageList              chat bubbles, markdown, auto-scroll
  Composer                 textarea, send, reset, Dev samples menu
  FileUpload               drag-drop, previews (img/video/pdf), file chips
  AgentTrace               safe workflow audit log (NOT chain-of-thought)
  ArtifactRenderer         invoice / candidate / video / table / image / json
  EvaluationPanel          checklist + confidence bar + warnings
  HumanReviewControls      approve / reject / needs-review (UI state only)
lib/api.ts                 BACKEND INTEGRATION POINT
lib/streamClient.ts        NDJSON/SSE parser
lib/mockEvents.ts          generic fallback + DEV_SAMPLES (developer testing)
lib/types.ts               shared contract (keep in sync with backend)
```

## Key behaviours

- Agent trace shows a **safe workflow audit log** — never hidden chain-of-thought.
- Stream terminates without `done` → treated as error, UI unlocks (no stuck spinner).
- **Mock fallback is visible**: when the backend is unavailable and mock fires, the trace shows a `mock_fallback` warning step and the chat opens with a notice. Never a silent fake success.
- **Human review controls are hidden by default** and appear only when `features.showHumanReviewControls: true` or the backend sends `{ "type": "human_review", "required": true }`, or artifact/evaluation signals review is needed.
- **Evaluation panel** is optional — hidden when `showEvaluationPanel: false` and no `evaluation` event arrives.
- Blob URLs (image/video/PDF previews) are revoked on file removal and on reset — no memory leaks.
- Video dev sample references `/public/sample-video.mp4` (not bundled). Player self-hides if absent; scene list still renders.
- File extraction is the backend's job — frontend only previews.
