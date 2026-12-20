import { Link } from "react-router-dom";
import type { CandidateItem, Page as ApiPage } from "../lib/api";
import { api } from "../lib/api";
import { fmtInt, fmtNum, fmtTime } from "../lib/format";
import { componentStatus, domainSeverity, useStatus } from "../lib/status";
import { POLL_MS, useLiveQuery } from "../lib/viewState";
import { useT } from "../lib/i18n";
import { SystemIndicator } from "../components/StatusIndicator";
import { StatusIndicator } from "../components/StatusIndicator";
import { ViewStateView } from "../components/States";
import { Fact, PageHeader, Section } from "../components/Page";
import { COMPONENTS } from "./Health";

function Kpi({ to, label, value, title }: { to: string; label: string; value: string; title?: string }) {
  return (
    <Link to={to} className="panel" title={title}
          style={{ padding: 16, display: "block", textDecoration: "none", color: "inherit", margin: 0 }}>
      <p className="t-label">{label}</p>
      <p className="t-display mono" style={{ marginTop: 8 }}>{value}</p>
    </Link>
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
                   empty={<p className="t-meta">No confirmed domains yet.</p>}>
      {(p) => (
        <table className="tbl" aria-label="Recent confirmed domains">
          <colgroup><col style={{ width: 88 }} /><col /><col style={{ width: 96 }} /><col style={{ width: 176 }} /></colgroup>
          <thead><tr><th>{t("col.time")}</th><th>{t("col.domain")}</th><th>{t("col.campaign")}</th><th>{t("col.status")}</th></tr></thead>
          <tbody>
            {p.items.map((r) => {
              const sev = domainSeverity(r.status);
              return (
                <tr key={r.id}>
                  <td className="mono t-meta" title={r.first_seen}>{fmtTime(r.first_seen)}</td>
                  <td><Link to={`?domain=${r.id}`} className="link mono">{r.name}</Link></td>
                  <td>{r.campaign_id
                    ? <Link to={`/campaigns/${encodeURIComponent(r.campaign_id)}`} className="link mono">#{r.campaign_id.slice(0, 4)}</Link>
                    : <span className="t-meta">–</span>}</td>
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

/** Live operational overview: the signed-in home. Every figure comes from the shared /status poll; the recent
 *  list is one candidates request. No numbers are typed in — a loaded stack reads zeros honestly. */
export function DashboardPage() {
  const { t } = useT();
  const { state, query } = useStatus();
  return (
    <div>
      <PageHeader title={t("nav.dashboard")} meta="Live overview, refreshed every 5 seconds." />
      <ViewStateView state={state} what="the live overview" empty={null} onRetry={() => query.refetch()}
                     skeleton={<div className="panel" style={{ height: 160, background: "var(--sunken)" }} aria-busy="true" />}>
        {(s) => (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 16, marginBottom: 24 }}>
              <Kpi to="/queue?status=candidate" label="Candidates" value={fmtInt(s.metrics.domains_candidate)}
                   title="Suspicious names waiting for page confirmation" />
              <Kpi to="/queue?status=confirmed" label="Confirmed" value={fmtInt(s.metrics.domains_confirmed)}
                   title="Domains confirmed on page evidence" />
              <Kpi to="/campaigns" label="Active campaigns" value={fmtInt(s.metrics.campaigns_active)}
                   title="Campaigns with linked infrastructure" />
              <Kpi to="/queue" label="Certificates per second" value={fmtNum(s.stream.certs_per_sec, s.stream.certs_per_sec < 10 ? 1 : 0)}
                   title={`Stream ${s.stream.mode}, ${s.stream.connection}`} />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: 24 }}>
              <Section id="dash-recent" title="Recent confirmed domains">
                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 16, marginBottom: 16 }}>
                  <Fact label="New candidates (last hour)">{fmtInt(s.metrics.candidates_last_hour)}</Fact>
                  <Fact label="Confirmed (last hour)">{fmtInt(s.metrics.confirmations_last_hour)}</Fact>
                </div>
                <RecentConfirmed />
              </Section>
              <Section id="dash-pipeline" title="Pipeline health"
                       aside={<Link to="/health" className="link" style={{ textDecoration: "none" }}>Open system health</Link>}>
                <table className="tbl" aria-label="Pipeline health">
                  <colgroup><col /><col style={{ width: 144 }} /></colgroup>
                  <tbody>
                    {COMPONENTS.map((c) => (
                      <tr key={c.key}><td>{c.label}</td><td><SystemIndicator status={componentStatus(s, c.key)} /></td></tr>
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
