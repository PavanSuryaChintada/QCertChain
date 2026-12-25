import { Link, useNavigate } from "react-router-dom";
import { ARCH_INTRO, ARCH_STEPS, STACK, type ArchStep } from "../explain/architecture";
import { FRAMING } from "../explain/framing";
import { MEASURED } from "../explain/measured";
import type { ComponentKey, SystemStatus } from "../lib/api";
import { fmtInt, fmtNum } from "../lib/format";
import { SYS_LABEL, type SysStatus, componentStatus, useStatus } from "../lib/status";
import { SystemIndicator } from "../components/StatusIndicator";
import { ErrorState, StaleBar } from "../components/States";
import { PageHeader } from "../components/Page";

// Hand-authored geometry. viewBox width 1000 so the text renders at 11.5px or larger at 1280x800.
const W = 152, H = 72, GAP = 52, M = 16;
const col = (i: number) => M + i * (W + GAP);
const ROW1 = 48, ROW_EMAIL = 168, ROW3 = 288;

type Kind = "input" | "stage" | "store";
interface ArchNode { id: string; name: string; does: string; x: number; y: number; kind: Kind; to: string; component: ComponentKey | "api"; dest: string }

export const ARCH_NODES: ArchNode[] = [
  { id: "ct", name: "CT firehose", does: "certstream v1.10.1", x: col(0), y: ROW1, kind: "input", to: "/queue?status=all", component: "ct", dest: "Live queue" },
  { id: "triage", name: "Triage", does: "Name scoring, <5 ms", x: col(1), y: ROW1, kind: "stage", to: "/queue?status=all", component: "triage", dest: "Live queue" },
  { id: "confirm", name: "Confirm", does: "2 strong signals", x: col(2), y: ROW1, kind: "stage", to: "/queue?status=confirmed", component: "confirm", dest: "Confirmed domains" },
  { id: "enrich", name: "Enrich", does: "TLS / DNS / RDAP", x: col(3), y: ROW1, kind: "stage", to: "/queue?status=confirmed", component: "enrich", dest: "Confirmed domains" },
  { id: "graph", name: "Campaign graph", does: "Shared infrastructure", x: col(4), y: ROW1, kind: "stage", to: "/campaigns", component: "graph", dest: "Campaigns" },
  { id: "interdiction", name: "Interdiction", does: "Takedown set (QUBO)", x: col(4), y: ROW3, kind: "stage", to: "/campaigns", component: "interdiction", dest: "Campaigns" },
  { id: "evidence", name: "Evidence", does: "Merkle + Ed25519", x: col(3), y: ROW3, kind: "store", to: "/evidence", component: "evidence", dest: "Evidence" },
  { id: "ledger", name: "Ledger", does: "Anchored hash only", x: col(2), y: ROW3, kind: "store", to: "/ledger", component: "ledger", dest: "Ledger" },
  { id: "console", name: "Console", does: "Analyst review", x: col(1), y: ROW3, kind: "stage", to: "/health", component: "api", dest: "System health" },
  { id: "email", name: "Email headers", does: "Paste or .eml upload", x: col(0), y: ROW_EMAIL, kind: "input", to: "/email", component: "email", dest: "Email analyzer" },
];

const FILL: Record<Kind, string> = { input: "var(--sunken)", stage: "var(--paper)", store: "var(--paper)" };

function nodeStatus(s: SystemStatus | undefined, n: ArchNode): { status: SysStatus; detail: string | null } {
  if (n.component === "api") return { status: s ? (s.health.status === "ok" ? "ok" : "degraded") : "none", detail: s ? `API ${s.health.status}` : null };
  return { status: componentStatus(s, n.component), detail: s?.components[n.component]?.detail ?? null };
}

function StatusSquare({ x, y, status }: { x: number; y: number; status: SysStatus }) {
  const color = status === "ok" ? "var(--ok)" : status === "degraded" ? "var(--degraded)" : "var(--failed)";
  if (status === "ok") return <rect className="status-sq" x={x} y={y} width={8} height={8} fill={color} />;
  if (status === "degraded") return <g><rect x={x + 0.5} y={y + 0.5} width={7} height={7} fill="none" stroke={color} /><rect className="status-sq" x={x} y={y} width={4} height={8} fill={color} /></g>;
  if (status === "failed") return <g><rect x={x + 0.5} y={y + 0.5} width={7} height={7} fill="none" stroke={color} /><line x1={x + 0.5} y1={y + 7.5} x2={x + 7.5} y2={y + 0.5} stroke={color} /></g>;
  return <rect x={x + 0.5} y={y + 0.5} width={7} height={7} fill="none" stroke={color} />;
}

function EdgeLabel({ x, y, value, unit }: { x: number; y: number; value: string; unit: string }) {
  return (
    <g>
      <text x={x} y={y} textAnchor="middle" className="svg-mono" style={{ fill: "var(--ink)", fontWeight: 500 }}>{value}</text>
      <text x={x} y={y + 16} textAnchor="middle" className="svg-text">{unit}</text>
    </g>
  );
}

export function ArchitectureDiagram({ status }: { status: SystemStatus | undefined }) {
  const nav = useNavigate();
  const mid = (n: ArchNode) => n.y + H / 2;
  const by = Object.fromEntries(ARCH_NODES.map((n) => [n.id, n]));
  const row1 = ["ct", "triage", "confirm", "enrich", "graph"];
  const row3 = ["interdiction", "evidence", "ledger", "console"];
  const m = status?.metrics;
  const counters = [
    { value: status ? fmtNum(status.stream.certs_per_sec, 0) : "–", unit: "certs/s" },
    { value: m ? fmtInt(m.candidates_last_hour) : "–", unit: "candidates/h" },
    { value: m ? fmtInt(m.confirmations_last_hour) : "–", unit: "confirmed/h" },
  ];
  return (
    <svg viewBox="0 0 1000 384" width="100%" style={{ maxWidth: 1000, display: "block" }} role="group" aria-label="System architecture with live status">
      <defs>
        <marker id="arrow" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M0 0 L8 4 L0 8 z" fill="var(--ink-2)" />
        </marker>
      </defs>
      {/* row 1, left to right */}
      {row1.slice(0, -1).map((id, i) => {
        const a = by[id], b = by[row1[i + 1]];
        return <line key={id} x1={a.x + W} y1={mid(a)} x2={b.x - 2} y2={mid(b)} stroke="var(--ink-2)" strokeWidth={1.25} markerEnd="url(#arrow)" />;
      })}
      {counters.map((c, i) => <EdgeLabel key={c.unit} x={col(i) + W + GAP / 2} y={20} {...c} />)}
      {/* wrap: campaign graph down to interdiction */}
      <line x1={by.graph.x + W / 2} y1={ROW1 + H} x2={by.graph.x + W / 2} y2={ROW3 - 2} stroke="var(--ink-2)" strokeWidth={1.25} markerEnd="url(#arrow)" />
      {/* row 3, right to left */}
      {row3.slice(0, -1).map((id, i) => {
        const a = by[id], b = by[row3[i + 1]];
        return <line key={id} x1={a.x} y1={mid(a)} x2={b.x + W + 2} y2={mid(b)} stroke="var(--ink-2)" strokeWidth={1.25} markerEnd="url(#arrow)" />;
      })}
      {/* email headers: a second input into triage */}
      <polyline points={`${col(0) + W},${ROW_EMAIL + H / 2} ${col(1) + W / 2},${ROW_EMAIL + H / 2} ${col(1) + W / 2},${ROW1 + H + 2}`}
                fill="none" stroke="var(--ink-2)" strokeWidth={1.25} strokeDasharray="4 3" markerEnd="url(#arrow)" />
      <text x={col(1) + W / 2 + 8} y={ROW_EMAIL + H / 2 - 8} className="svg-text">link domains</text>

      {ARCH_NODES.map((n) => {
        const st = nodeStatus(status, n);
        const go = () => nav(n.to);
        return (
          <g key={n.id} className="arch-node" role="link" tabIndex={0} data-node={n.id} data-status={st.status}
             aria-label={`${n.name}: ${n.does}. Status ${SYS_LABEL[st.status]}. Opens ${n.dest}.`}
             onClick={go} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } }}>
            <title>{`${n.name}: ${SYS_LABEL[st.status]}${st.detail ? ` - ${st.detail}` : ""}`}</title>
            <rect className="box" x={n.x + 0.5} y={n.y + 0.5} width={W - 1} height={H - 1} fill={FILL[n.kind]}
                  stroke="var(--hairline-firm)" strokeWidth={1} strokeDasharray={n.kind === "input" ? "4 3" : undefined} />
            {n.kind === "store" && <rect x={n.x} y={n.y} width={3} height={H} fill="var(--ink-3)" />}
            <text x={n.x + 12} y={n.y + 22} style={{ fontFamily: "var(--font-sans)", fontSize: 13, fontWeight: 600, fill: "var(--ink)" }}>{n.name}</text>
            <text x={n.x + 12} y={n.y + 40} className="svg-text">{n.does}</text>
            <StatusSquare x={n.x + 12} y={n.y + 52} status={st.status} />
            <text x={n.x + 26} y={n.y + 60} className="svg-text">{SYS_LABEL[st.status]}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function Legend() {
  const item = (svg: React.ReactNode, text: string) => (
    <li style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
      <svg width="24" height="16" aria-hidden="true">{svg}</svg>
      <span>{text}</span>
    </li>
  );
  return (
    <ul className="t-meta" aria-label="Legend" style={{ display: "flex", gap: 24, flexWrap: "wrap", marginTop: 12 }}>
      {item(<rect x="0.5" y="0.5" width="23" height="15" fill="var(--sunken)" stroke="var(--hairline-firm)" strokeDasharray="4 3" />, "Input source")}
      {item(<rect x="0.5" y="0.5" width="23" height="15" fill="var(--paper)" stroke="var(--hairline-firm)" />, "Pipeline stage")}
      {item(<g><rect x="0.5" y="0.5" width="23" height="15" fill="var(--paper)" stroke="var(--hairline-firm)" /><rect x="0" y="0" width="3" height="16" fill="var(--ink-3)" /></g>, "Record store")}
      <li><SystemIndicator status="ok" label="Ok" /></li>
      <li><SystemIndicator status="degraded" label="Degraded (half-filled)" /></li>
      <li><SystemIndicator status="failed" label="Failed (crossed, grey)" /></li>
      <li><SystemIndicator status="none" label="No report (hollow)" /></li>
      <li>Click a stage to open its page.</li>
    </ul>
  );
}

const POSITIONS = [
  { title: "Nothing is ever sent", body: "Takedown plans and abuse reports are generated for review. A database constraint pins sent=false: no code path submits a report, files a form or calls a registrar." },
  { title: "Two strong signals to confirm", body: "A name match only nominates a candidate. A domain is confirmed only when two independent strong signals are found on the fetched page — credentials posted to a foreign origin, a login form cloned from a known kit, or a matching favicon hash — and the database rejects a confirmation with fewer." },
  { title: "Hashes on-chain, never evidence content", body: "The ledger holds Merkle roots, kit fingerprints, counts and the reporting organisation. Pages, screenshots, domain names and personal data never leave the evidence store." },
];

/** One step: what it does, the code that does it, its generated measurement and where to see it live. */
function ArchStepRow({ s }: { s: ArchStep }) {
  const m = s.measured ? MEASURED.find((x) => x.id === s.measured) : undefined;
  return (
    <li className="arch-step" data-testid={`arch-step-${s.id}`}>
      <p className="arch-step-title">{s.title}</p>
      <p className="prose ink-2">{s.text}</p>
      {s.id === "takedown" && <p className="prose ink-2">{FRAMING}</p>}
      <p className="arch-code"><span className="t-label">Code</span>{s.code.map((f) => <code key={f}>{f}</code>)}</p>
      {(m || s.live) && (
        <p className="arch-meta">
          {m && (
            <span data-testid="arch-measured">
              Measured: {m.value} {m.stat === "p95" ? "at the 95th percentile" : "median"}{m.n && ` over ${m.n} ${m.unit}`}
            </span>
          )}
          {s.live && <Link className="link" to={s.live.to}>{s.live.label}</Link>}
        </p>
      )}
    </li>
  );
}

/** Owner request 2026-10-10: below the diagram, how it works in plain words, the code behind it, the tech stack. */
function StepByStep() {
  return (
    <section className="panel panel-body" style={{ marginTop: 24 }} aria-labelledby="arch-how">
      <h2 id="arch-how" className="t-section">How it works, step by step</h2>
      <p className="prose ink-2" style={{ marginTop: 8 }}>{ARCH_INTRO}</p>
      <ol className="arch-steps">{ARCH_STEPS.map((s) => <ArchStepRow key={s.id} s={s} />)}</ol>
      <h2 className="t-section" style={{ marginTop: 24 }}>Tech stack</h2>
      <table className="kv arch-stack" aria-label="Tech stack" style={{ marginTop: 8 }}>
        <thead><tr><th scope="col">Part</th><th scope="col">Tech</th></tr></thead>
        <tbody>{STACK.map((r) => <tr key={r.part}><th scope="row">{r.part}</th><td>{r.tech}</td></tr>)}</tbody>
      </table>
    </section>
  );
}

/** Where the pipeline scales and where it does not — the honest throughput story for a technical reviewer. */
function Scaling() {
  return (
    <section className="panel panel-body" style={{ marginTop: 24 }} aria-labelledby="arch-scale">
      <h2 id="arch-scale" className="t-section">How it scales</h2>
      <p className="prose ink-2" style={{ marginTop: 8 }}>
        The pipeline is a funnel, and the stages are decoupled by a queue, so each scales on its own. The wide, cheap
        end runs on the whole firehose; the narrow, expensive end runs only on what survives it. The complexity is not
        the bottleneck — one specific stage is.
      </p>
      <ol className="arch-steps">
        <li className="arch-step">
          <p className="arch-step-title">Triage carries the firehose</p>
          <p className="prose ink-2">A pure-maths name score at under 2 ms each handles the ~200,000 certificates a
            minute and passes only the suspects downstream — under 1% of the stream (the phishing base rate is ~0.1%,
            about 1 in 1,000). Measured ingest: ~1,840 certs/sec on one process (≈110k/min); the full firehose with a
            second. This stage is not the bottleneck.</p>
        </li>
        <li className="arch-step">
          <p className="arch-step-title">The confirmation gate is the bottleneck</p>
          <p className="prose ink-2">Confirming a candidate renders its page in a headless browser — seconds of CPU
            and memory each. That is the stage that would strain under a surge, not the shape of the pipeline.</p>
        </li>
        <li className="arch-step">
          <p className="arch-step-title">How the gate scales — built in, and next</p>
          <p className="prose ink-2">Built in: the confirmation workers are stateless behind the Redis queue, so
            adding workers raises throughput linearly, and the triage threshold is a load valve — raise it to shed
            candidate volume, trading a little recall for speed. Next: pool and reuse browsers instead of launching one
            per page, and confirm one representative per campaign (a 400-domain kit shares its infrastructure) instead
            of every domain.</p>
        </li>
      </ol>
      <p className="prose ink-2" style={{ marginTop: 12 }}>
        Upscaling to a bigger target is addition, not a rewrite, because
        the stages are stateless and queue-decoupled: shard the stream across more ingest processes (~1,840 certs/sec
        each) for a larger firehose, add triage cores (pure maths, linear), add confirmation workers behind the queue
        for more candidates, and add Postgres read replicas for the read-heavy console. Grow only the stage that is hot;
        the triage threshold tunes the filter ratio to the capacity you run.
      </p>
    </section>
  );
}

export function ArchitecturePage() {
  const { state, data, query } = useStatus();
  return (
    <div>
      <PageHeader title="Architecture" meta="The live pipeline. Each stage shows its status from the batched status poll (every 5s)." />
      {state.kind === "data" && state.staleSince !== null && <StaleBar since={state.staleSince} error={state.error} what="status" />}
      {state.kind === "error" && <div style={{ marginBottom: 8 }}><ErrorState error={state.error} what="the system status" onRetry={() => query.refetch()} /></div>}
      <section className="panel" style={{ padding: 16 }} aria-label="Architecture diagram" data-tour="architecture">
        <ArchitectureDiagram status={data} />
        <Legend />
      </section>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 16, marginTop: 24 }}>
        {POSITIONS.map((p) => (
          <section key={p.title} className="panel panel-body">
            <h2 className="t-section">{p.title}</h2>
            <p className="prose ink-2" style={{ marginTop: 8 }}>{p.body}</p>
          </section>
        ))}
      </div>
      <StepByStep />
      <Scaling />
      <section className="panel panel-body" style={{ marginTop: 24 }} aria-labelledby="arch-design">
        <h2 id="arch-design" className="t-section">System design and scaling</h2>
        <p className="prose ink-2" style={{ marginTop: 8 }}>Solid boxes are built; dashed boxes are planned. ×N runs as many copies, ×1 runs as one.</p>
        <a href="/system-design.png" target="_blank" rel="noreferrer">
          <img src="/system-design.png" alt="QCertChain system design: CT source and ingest feed Redis streams; triage, confirm, enrich, campaign graph, interdiction, evidence and anchor workers; Postgres, EVM ledger and object storage; abuse report, takedown plan and honey-token alert actions"
               style={{ display: "block", width: "100%", height: "auto", marginTop: 16, border: "1px solid var(--hairline)" }} />
        </a>
      </section>
    </div>
  );
}
