import { Link } from "react-router-dom";
import type { Complaint } from "../lib/api";
import { api } from "../lib/api";
import { fmtDateTime } from "../lib/format";
import { useLiveQuery } from "../lib/viewState";
import { PageHeader } from "../components/Page";
import { ViewStateView } from "../components/States";

const PATH = [
  { key: "received", label: "Received by the desk" },
  { key: "acknowledged", label: "Acknowledged" },
  { key: "under_review", label: "Under review" },
  { key: "outcome", label: "Site offline, or awaiting host action" },
];

/** One ticket: where it is on the desk's path, each step with its time; steps not reached yet stay grey. */
function Ticket({ c }: { c: Complaint }) {
  const at = new Map(c.timeline.map((s) => [s.key, s]));
  const outcome = at.get("site_offline") ?? at.get("awaiting_host");
  return (
    <article className="panel" style={{ marginBottom: 16 }} aria-label={`Complaint ${c.ticket_id}`}>
      <div className="panel-head" style={{ flexWrap: "wrap" }}>
        <div style={{ minWidth: 0 }}>
          <p className="t-section mono">{c.ticket_id}</p>
          <p className="t-meta">
            <Link to={`/complaints?domain=${c.domain_id}`} className="link mono" style={{ overflowWrap: "anywhere" }}>{c.name}</Link>
            {" · filed "}{fmtDateTime(c.filed_at)}{c.recipient ? <> · for <span className="mono">{c.recipient}</span></> : null}
          </p>
        </div>
        <p style={{ fontWeight: 600 }}>{c.label}</p>
      </div>
      <div className="panel-body">
        <ol className="timeline" aria-label="Desk steps">
          {PATH.map((p, i) => {
            const s = p.key === "outcome" ? outcome : at.get(p.key);
            const last = s && s === c.timeline[c.timeline.length - 1];
            return (
              <li key={p.key} className={[s ? "done" : "", last ? "end" : ""].join(" ").trim() || undefined}
                  aria-current={last ? "step" : undefined}>
                <p className="t-label">Step {i + 1}</p>
                <p>{s ? s.label : p.label}</p>
                <p className="t-meta mono">{s ? fmtDateTime(s.at) : "not yet"}</p>
              </li>
            );
          })}
        </ol>
        <p className="t-meta" style={{ marginTop: 8 }}>
          {c.site_up == null ? "The site has not been re-checked since filing."
            : c.site_up ? `Site online at our last re-check, ${fmtDateTime(c.site_checked_at)}.`
            : `Site offline at our last re-check, ${fmtDateTime(c.site_checked_at)}.`}
          {" "}The last step comes from our own scheduled re-check of the site, not from the desk.
        </p>
      </div>
    </article>
  );
}

export function ComplaintsPage() {
  const { state, query } = useLiveQuery<Complaint[]>({ queryKey: ["complaints"], queryFn: (s) => api.complaints(s), poll: 15000 });
  return (
    <div>
      <PageHeader title="Complaints" meta="Track every abuse report you have filed. Updates every 15 seconds." />
      <p className="panel" style={{ padding: 12, marginBottom: 16, borderLeft: "3px solid var(--ink)" }}>
        <strong>Simulated desk.</strong> Filing hands the generated report to a dummy abuse-desk SDK inside QCertChain, so the
        tracking can be shown end to end. No email is sent, no form is filed, no registrar or host is contacted.
      </p>
      <ViewStateView state={state} what="your complaints" onRetry={() => query.refetch()}
                     skeleton={<div className="panel" style={{ height: 160, background: "var(--sunken)" }} aria-busy="true" />}
                     empty={<p className="t-meta">No complaints yet. Open a confirmed domain (<Link to="/queue?status=confirmed" className="link">confirmed list</Link>) and press File complaint.</p>}>
        {(cs) => <>{cs.map((c) => <Ticket key={c.ticket_id} c={c} />)}</>}
      </ViewStateView>
    </div>
  );
}
