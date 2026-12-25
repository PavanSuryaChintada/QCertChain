import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { CandidateCounts, CandidateItem, Complaint, Page as ApiPage, PublicFeed } from "../lib/api";
import { api } from "../lib/api";
import { type LiveCert, createThrottledStream } from "../lib/sse";
import { fmtInt, fmtNum, fmtTime } from "../lib/format";
import { componentStatus, domainSeverity, useStatus } from "../lib/status";
import { POLL_MS, useLiveQuery } from "../lib/viewState";
import { useT } from "../lib/i18n";
import { SystemIndicator } from "../components/StatusIndicator";
import { StatusIndicator } from "../components/StatusIndicator";
import { ViewStateView } from "../components/States";
import { PageHeader, Section } from "../components/Page";
import { COMPONENTS } from "./Health";
import { DomainCell } from "./LiveQueue";
import { useSavedView } from "../lib/snapshot";

function Kpi({ to, label, value, sub, title }: { to: string; label: string; value: string; sub?: string; title?: string }) {
  return (
    <Link to={to} className="panel kpi" title={title}>
      <p className="t-label">{label}</p>
      <p className="t-display mono" style={{ marginTop: 8 }}>{value}</p>
      {sub && <p className="t-meta kpi-sub">{sub}</p>}
    </Link>
  );
}

const watching = (b: string[] | null | undefined) => (b?.length ? b.join(", ") : "every brand");

/** Your brands' certificates as they arrive (live), on top of the newest ones already in the database. Every other
 *  certificate is still checked; only the count says so here. */
function LiveForYou({ brands }: { brands: string[] | null | undefined }) {
  const [live, setLive] = useState<(LiveCert & { key: number })[]>([]);
  const [seen, setSeen] = useState(0);
  const key = (brands ?? []).join("|");
  useEffect(() => {
    let n = 0;
    const set = new Set(brands ?? []);
    setLive([]);
    return createThrottledStream("/certs/live", (batch) => {
      setSeen((s) => s + batch.length);
      const hits = batch.filter((c) => c.is_candidate && (!set.size || (c.brand && set.has(c.brand))));
      if (hits.length) setLive((prev) => [...hits.map((h) => ({ ...h, key: n++ })).reverse(), ...prev].slice(0, 12));
    });
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  const feed = useLiveQuery<PublicFeed>({ queryKey: ["dash-totals"], queryFn: (s) => api.publicCerts(s), poll: POLL_MS, isEmpty: () => false });
  const recent = useLiveQuery<ApiPage<CandidateItem>>({ queryKey: ["dash-recent", key], queryFn: (s) => api.candidates({ limit: 12 }, s), poll: 15000 });
  const liveIds = new Set(live.map((l) => l.domain_id));
  const older = (recent.data?.items ?? []).filter((r) => !liveIds.has(r.id)).slice(0, Math.max(0, 12 - live.length));
  const t = feed.data?.totals;
  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "4px 24px", marginBottom: 12 }}>
        <span className="t-meta">Now <span className="mono ink">{feed.data ? fmtNum(feed.data.certs_per_sec, 0) : "–"}</span> certs/s</span>
        <span className="t-meta">Checked in total <span className="mono ink">{t?.certs != null ? fmtInt(t.certs) : "–"}</span></span>
        <span className="t-meta">Passed this page <span className="mono ink">{fmtInt(seen)}</span></span>
      </div>
      <ol className="live-strip" aria-label={`Certificates for ${watching(brands)}`}>
        {live.map((c) => (
          <li key={c.key} className="match">
            <span>{fmtTime(c.ts)}</span>
            {c.domain_id ? <Link to={`/queue?status=all&domain=${c.domain_id}`} className="link">{c.name}</Link> : <span>{c.name}</span>}
          </li>
        ))}
        {older.map((r) => (
          <li key={r.id}>
            <span>{fmtTime(r.first_seen)}</span>
            <Link to={`/queue?status=all&domain=${r.id}`} style={{ color: "inherit" }}>{r.name}</Link>
          </li>
        ))}
        {live.length + older.length === 0 && <li><span /><span>No certificate for {watching(brands)} yet. The log is being watched.</span></li>}
      </ol>
      <p className="t-meta" style={{ marginTop: 8 }}>Bold: arrived while this page was open. Grey: earlier. Each is suspicious by name until its page is checked.</p>
    </div>
  );
}

function RecentConfirmed() {
  const { t } = useT();
  const { state, query } = useLiveQuery<ApiPage<CandidateItem>>({
    queryKey: ["dash-confirmed"],
    queryFn: (s) => api.candidates({ status: "confirmed", limit: 8 }, s),
    poll: POLL_MS,
  });
  return (
    <ViewStateView state={state} what="recent confirmed domains" onRetry={() => query.refetch()}
                   skeleton={<div style={{ height: 220, background: "var(--sunken)" }} aria-busy="true" />}
                   empty={<p className="t-meta">No confirmed domains yet. A domain is confirmed only when its page shows two independent strong proofs.</p>}>
      {(p) => (
        <table className="tbl" aria-label="Recent confirmed domains">
          <colgroup><col style={{ width: 88 }} /><col /><col style={{ width: 176 }} /></colgroup>
          <thead><tr><th>{t("col.time")}</th><th>{t("col.domain")}</th><th>{t("col.status")}</th></tr></thead>
          <tbody>
            {p.items.map((r) => {
              const sev = domainSeverity(r.status);
              return (
                <tr key={r.id}>
                  <td className="mono t-meta" title={r.first_seen}>{fmtTime(r.first_seen)}</td>
                  <td className="mono"><Link to={`?domain=${r.id}`} className="link"><DomainCell r={r} /></Link></td>
                  <td><StatusIndicator severity={sev.severity} label={t("status." + r.status)} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </ViewStateView>
  );
}

function ComplaintsBrief() {
  const { state, query } = useLiveQuery<Complaint[]>({ queryKey: ["complaints"], queryFn: (s) => api.complaints(s), poll: 15000 });
  return (
    <ViewStateView state={state} what="complaints" onRetry={() => query.refetch()}
                   skeleton={<div style={{ height: 120, background: "var(--sunken)" }} aria-busy="true" />}
                   empty={<p className="t-meta">No complaints yet. Open a confirmed domain and file its report with the simulated abuse desk.</p>}>
      {(cs) => (
        <table className="tbl" aria-label="Latest complaints">
          <colgroup><col style={{ width: 120 }} /><col /><col style={{ width: 200 }} /></colgroup>
          <thead><tr><th>Ticket</th><th>Domain</th><th>Desk status (simulated)</th></tr></thead>
          <tbody>
            {cs.slice(0, 5).map((c) => (
              <tr key={c.ticket_id}>
                <td className="mono"><Link to="/complaints" className="link">{c.ticket_id}</Link></td>
                <td className="mono" style={{ overflowWrap: "anywhere" }}>{c.name}</td>
                <td>{c.label}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </ViewStateView>
  );
}

/** The signed-in home, scoped to the organisation's own brands (Aditya sees Aditya). Every figure is fetched; a
 *  quiet stack reads zeros honestly. */
export function DashboardPage() {
  const { t } = useT();
  const { state, query } = useStatus();
  const counts = useLiveQuery<CandidateCounts>({ queryKey: ["candidate-counts", "", ""], queryFn: (s) => api.candidateCounts(undefined, s), poll: POLL_MS, isEmpty: () => false });
  const complaints = useLiveQuery<Complaint[]>({ queryKey: ["complaints"], queryFn: (s) => api.complaints(s), poll: 15000, isEmpty: () => false });
  const c = counts.data;
  const saved = useSavedView();
  const n = (x: number | undefined) => (x == null ? "–" : fmtInt(x));
  const open = (complaints.data ?? []).filter((x) => x.status !== "site_offline").length;
  return (
    <div>
      <PageHeader title={t("nav.dashboard")} meta={`Watching ${watching(c?.brands)}. Updates every 5 seconds.`} />
      <ViewStateView state={state} what="the live overview" empty={null} onRetry={() => query.refetch()}
                     skeleton={<div className="panel" style={{ height: 160, background: "var(--sunken)" }} aria-busy="true" />}>
        {(s) => (
          <>
            <div className="kpis">
              <Kpi to="/queue?status=confirmed" label="Confirmed phishing" value={n(c?.confirmed)}
                   sub={c?.confirmed_last_hour ? `${fmtInt(c.confirmed_last_hour)} in the last hour` : "Two strong proofs each"}
                   title="Confirmed on page evidence: two independent strong proofs" />
              <Kpi to="/queue?status=candidate" label="Suspicious names" value={n(c?.candidate)}
                   sub={c?.candidates_last_hour != null ? `${fmtInt(c.candidates_last_hour)} new in the last hour` : undefined}
                   title="Look-alike names waiting for page evidence. Suspicious, not verified." />
              {!!c?.drill && <Kpi to="/queue?status=all" label="Drill sites" value={n(c.drill)} sub="Owner verified: your own test sites"
                                  title="Look-alikes you built yourself (data/drill_domains.txt). Verified by you, not by the crawler." />}
              <Kpi to="/queue?status=all&site=down" label="Offline now" value={n(c?.site_down)}
                   sub={`${n(c?.rechecked_today)} re-checked in 24 h`} title="Found offline at the last scheduled re-check" />
              <Kpi to="/complaints" label="Open complaints" value={complaints.data ? fmtInt(open) : "–"} sub="Simulated abuse desk" />
              <Kpi to="/queue" label="Certificates per second" value={fmtNum(s.stream.certs_per_sec, s.stream.certs_per_sec < 10 ? 1 : 0)}
                   sub={saved ? "Saved" : s.stream.mode === "replay" ? "Replay" : "Live"} title={`Stream ${s.stream.mode}, ${s.stream.connection}`} />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))", gap: 24 }}>
              <Section id="dash-live" title={`Live certificates: ${watching(c?.brands)}`}
                       aside={<Link to="/queue?status=all" className="link" style={{ textDecoration: "none" }}>Open the live queue</Link>}>
                <LiveForYou brands={c?.brands} />
              </Section>
              <Section id="dash-recent" title="Recent confirmed domains">
                <RecentConfirmed />
              </Section>
              <Section id="dash-complaints" title="Complaints"
                       aside={<Link to="/complaints" className="link" style={{ textDecoration: "none" }}>Track all</Link>}>
                <ComplaintsBrief />
              </Section>
              <Section id="dash-pipeline" title="Pipeline health"
                       aside={<Link to="/health" className="link" style={{ textDecoration: "none" }}>Open system health</Link>}>
                <table className="tbl" aria-label="Pipeline health">
                  <colgroup><col /><col style={{ width: 144 }} /></colgroup>
                  <tbody>
                    {COMPONENTS.map((x) => (
                      <tr key={x.key}><td>{x.label}</td><td><SystemIndicator status={componentStatus(s, x.key)} /></td></tr>
                    ))}
                  </tbody>
                </table>
              </Section>
            </div>
          </>
        )}
      </ViewStateView>
    </div>
  );
}
