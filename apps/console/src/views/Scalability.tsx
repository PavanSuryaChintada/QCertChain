import { PageHeader, Section } from "../components/Page";

/** A funnel flowchart: the cheap, wide filter carries the whole firehose; the expensive, narrow gate sees under 1%.
 *  Hand-authored SVG in the same style as the architecture diagram. Figures are measured / design targets. */
function ScaleFlow() {
  const W = 200, H = 78, GAP = 52, Y = 64;
  const x = (i: number) => 16 + i * (W + GAP);
  const boxes = [
    { t: "CT firehose", s: "~200,000 certs/min", fill: "var(--sunken)", dash: true },
    { t: "Triage", s: "name score · < 1 ms", fill: "var(--paper)" },
    { t: "Evidence gate", s: "fetch page · 2 proofs", fill: "var(--paper)", tag: "bottleneck" },
    { t: "Confirmed", s: "evidence + ledger", fill: "var(--paper)", store: true },
  ];
  const arrows = ["the whole stream", "under 1% — 1 in 1,000", "verified"];
  const scale = [
    "+ ingest process\n= +~1,840 certs/sec",
    "+ cores\n(pure maths, linear)",
    "+ workers behind the queue\npool browsers",
    "Redis queue = headroom",
  ];
  const mid = Y + H / 2;
  return (
    <svg viewBox="0 0 1000 230" width="100%" style={{ maxWidth: 1000, display: "block" }} role="img"
         aria-label="Scaling funnel: a sub-millisecond filter carries the whole firehose; under 1% reaches the expensive browser gate, which scales by adding stateless workers.">
      <defs>
        <marker id="sarrow" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M0 0 L8 4 L0 8 z" fill="var(--ink-2)" />
        </marker>
      </defs>
      {boxes.slice(0, -1).map((_, i) => (
        <g key={i}>
          <line x1={x(i) + W} y1={mid} x2={x(i + 1) - 2} y2={mid} stroke="var(--ink-2)" strokeWidth={1.25} markerEnd="url(#sarrow)" />
          <text x={x(i) + W + GAP / 2} y={mid - 10} textAnchor="middle" className="svg-text">{arrows[i]}</text>
        </g>
      ))}
      {boxes.map((b, i) => (
        <g key={b.t}>
          <rect className="box" x={x(i) + 0.5} y={Y + 0.5} width={W - 1} height={H - 1} fill={b.fill}
                stroke="var(--hairline-firm)" strokeWidth={1} strokeDasharray={b.dash ? "4 3" : undefined} />
          {b.store && <rect x={x(i)} y={Y} width={3} height={H} fill="var(--ink-3)" />}
          <text x={x(i) + 14} y={Y + 26} style={{ fontFamily: "var(--font-sans)", fontSize: 13, fontWeight: 600, fill: "var(--ink)" }}>{b.t}</text>
          <text x={x(i) + 14} y={Y + 44} className="svg-text">{b.s}</text>
          {b.tag && <text x={x(i) + W - 12} y={Y + 18} textAnchor="end" className="svg-mono" style={{ fill: "var(--degraded)" }}>{b.tag}</text>}
          {scale[i].split("\n").map((ln, j) => (
            <text key={j} x={x(i) + W / 2} y={Y + H + 20 + j * 13} textAnchor="middle" className="svg-mono" style={{ fill: "var(--ink-2)" }}>{ln}</text>
          ))}
        </g>
      ))}
      <text x={16 + W / 2} y={Y - 12} textAnchor="middle" className="svg-text" style={{ fontWeight: 600 }}>cheap · wide</text>
      <text x={x(2) + W / 2} y={Y - 12} textAnchor="middle" className="svg-text" style={{ fontWeight: 600 }}>expensive · narrow</text>
    </svg>
  );
}

const LEVERS = [
  { t: "Bigger firehose", d: "Shard the stream across more ingest processes — ~1,840 certs/sec each; two cover the full ~200k/min global CT stream." },
  { t: "More names to score", d: "Add triage cores. It's pure maths, stateless and embarrassingly parallel — throughput rises linearly." },
  { t: "More candidates to confirm", d: "Add confirmation workers behind the Redis queue, and pool the browser (launch once, not per page). This is the only expensive stage, and it sees under 1% of the stream." },
  { t: "A read-heavy console", d: "Reads dominate writes, so add Postgres read replicas and lean on the cached, batched reads the console already uses." },
  { t: "A sudden surge", d: "The Redis queue decouples every stage so a spike buffers instead of crashing; the triage threshold is a dial to shed load before anything strains." },
];

export function ScalabilityPage() {
  return (
    <div>
      <PageHeader title="Scalability" meta="Why the pipeline scales to the whole certificate firehose — and how to take it further." />
      <section className="panel panel-body" aria-label="Scaling funnel">
        <ScaleFlow />
      </section>
      <p className="timing-summary" style={{ marginTop: 24 }}>
        <span className="timing-summary-num">1 in 1,000</span>
        <span>certificates is phishing — the ~0.1% base rate the whole design is built on (≈99.9% / 0.1%). The cheap
          triage stage absorbs the other 999 in sub-millisecond maths, so under 1% of the
          200,000-per-minute firehose reaches the expensive browser gate. Measured ingest: ~1,840 certificates/second on
          one process; the full firehose with a second. It's Pareto taken to the extreme — the vital few are a fraction
          of a percent, not the usual 20%.</span>
      </p>
      <Section id="sec-levers" title="How to scale it up — add, don't rebuild">
        <p className="prose ink-2" style={{ marginBottom: 12 }}>
          Every stage is stateless and decoupled by the queue, so you grow whichever one is hot. A 2× or 10× target is
          more workers, not a re-architecture.
        </p>
        <dl className="landing-items">
          {LEVERS.map((l) => (
            <div key={l.t} className="landing-item">
              <dt>{l.t}</dt>
              <dd className="ink-2">{l.d}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </div>
  );
}
