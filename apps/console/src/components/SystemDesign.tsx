// Owner request 2026-12-25: the system design picture, on Architecture and on the public home page.
export function SystemDesign() {
  return (
    <section className="panel panel-body" style={{ marginTop: 24 }} aria-labelledby="arch-design">
      <h2 id="arch-design" className="t-section">System design and scaling</h2>
      <p className="prose ink-2" style={{ marginTop: 8 }}>Solid boxes are built; dashed boxes are planned. ×N runs as many copies, ×1 runs as one.</p>
      <a href="/system-design.png" target="_blank" rel="noreferrer">
        <img src="/system-design.png" alt="QCertChain system design: CT source and ingest feed Redis streams; triage, confirm, enrich, campaign graph, interdiction, evidence and anchor workers; Postgres, EVM ledger and object storage; abuse report, takedown plan and honey-token alert actions"
           style={{ display: "block", width: "100%", height: "auto", marginTop: 16, border: "1px solid var(--hairline)" }} />
      </a>
    </section>
  );
}
