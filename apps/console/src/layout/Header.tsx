import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertsBell } from "./Alerts";
import { api, type CandidateCounts } from "../lib/api";
import { POLL_MS, useLiveQuery } from "../lib/viewState";
import { fmtInt, fmtNum } from "../lib/format";
import { SYS_LABEL, useStatus, worstStatus } from "../lib/status";
import { SystemIndicator } from "../components/StatusIndicator";
import { truncateHash } from "../lib/format";
import { HelpButton } from "../help/HelpPanel";
import { LanguageSwitcher } from "../components/LanguageSwitcher";

const SECTION: Record<string, string> = {
  architecture: "Architecture", queue: "Live queue", campaigns: "Campaigns", evidence: "Evidence", email: "Email analyzer",
  ledger: "Ledger", metrics: "Metrics", health: "System health", ops: "Ops log", technical: "Technical approach",
  tour: "How it works", scalability: "Scalability", complaints: "Complaints", monitor: "Site monitor",
};

/** On every page: find a domain among this organisation's look-alikes. Opens the live queue filtered by the text. */
export function DomainSearch() {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const t = q.trim();
    nav(t ? `/queue?status=all&q=${encodeURIComponent(t)}` : "/queue");
  };
  return (
    <form role="search" onSubmit={submit} className="hdr-search">
      <label htmlFor="hdr-q" className="sr-only">Search domains</label>
      <input id="hdr-q" className="input" type="search" placeholder="Search domains" value={q} autoComplete="off"
             spellCheck={false} onChange={(e) => setQ(e.target.value)} />
    </form>
  );
}

export function Breadcrumb() {
  const { pathname } = useLocation();
  const parts = pathname.split("/").filter(Boolean);
  const crumbs: { to: string; label: string; mono?: boolean }[] = [{ to: "/", label: "Dashboard" }];
  if (parts[0]) crumbs.push({ to: `/${parts[0]}`, label: SECTION[parts[0]] ?? parts[0] });
  if (parts[1]) crumbs.push({ to: pathname, label: truncateHash(decodeURIComponent(parts[1])), mono: true });
  return (
    <nav aria-label="Breadcrumb" style={{ minWidth: 0, overflow: "hidden" }}>
      <ol style={{ display: "flex", gap: 8, alignItems: "center", whiteSpace: "nowrap" }}>
        {crumbs.map((c, i) => (
          <li key={c.to} style={{ display: "flex", gap: 8, alignItems: "center" }}>
            {i > 0 && <span className="ink-3" aria-hidden="true">/</span>}
            {i === crumbs.length - 1 ? (
              <span aria-current="page" className={c.mono ? "mono" : undefined} style={{ fontWeight: 500 }}>{c.label}</span>
            ) : (
              <Link to={c.to} className="link" style={{ textDecoration: "none" }}>{c.label}</Link>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Stat({ label, children, title }: { label: string; children: React.ReactNode; title?: string }) {
  return (
    <span title={title} style={{ display: "inline-flex", gap: 8, alignItems: "baseline", whiteSpace: "nowrap" }}>
      <span className="t-meta">{label}</span>
      <span className="t-data">{children}</span>
    </span>
  );
}

export function Header() {
  const { data, state } = useStatus();
  const counts = useLiveQuery<CandidateCounts>({ queryKey: ["candidate-counts", "", ""], queryFn: (s) => api.candidateCounts(undefined, s),
                                                 poll: POLL_MS, isEmpty: () => false, enabled: !!data });
  const worst = worstStatus(data);
  const failedReq = state.kind === "error" || (state.kind === "data" && state.staleSince !== null);
  return (
    <header className="topbar">
      <Breadcrumb />
      <DomainSearch />
      <div className="hdr-right">
        <Stat label="Ingest" title={data ? `Stream ${data.stream.mode}, ${data.stream.connection}` : undefined}>
          {data ? `${fmtNum(data.stream.certs_per_sec, data.stream.certs_per_sec < 10 ? 1 : 0)} certs/s` : "–"}
          {data?.stream.mode === "replay" && (
            <span className="t-meta" data-testid="replay-clock">
              {" · Replay"}
              {data.stream.virtual_time && <> · <span className="mono">{data.stream.virtual_time.slice(11, 16)} UTC</span></>}
              {data.stream.replay_speed && <> · <span className="mono">{fmtNum(data.stream.replay_speed, 0)}×</span></>}
            </span>
          )}
        </Stat>
        <Stat label="Suspicious names" title="Look-alikes of your brands waiting for page evidence">
          {counts.data ? fmtInt(counts.data.candidate) : "–"}
        </Stat>
        <Link to="/health" style={{ textDecoration: "none", color: "inherit" }} title="Open system health">
          <SystemIndicator status={failedReq ? "failed" : worst}
                           label={failedReq ? "Status unavailable" : worst === "ok" ? "All systems ok" : SYS_LABEL[worst]} />
        </Link>
        <AlertsBell />
        <LanguageSwitcher />
        <HelpButton />
      </div>
    </header>
  );
}
