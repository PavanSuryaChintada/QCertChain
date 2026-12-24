import { NavLink } from "react-router-dom";
import { setKey } from "../lib/auth";
import { useStatus } from "../lib/status";
import { useT } from "../lib/i18n";
import { Button } from "../components/Button";

export const NAV = [
  { to: "/", label: "Dashboard", tkey: "nav.dashboard", end: true },
  { to: "/architecture", label: "Architecture", tkey: "nav.overview" },
  { to: "/tour", label: "How it works", tkey: "nav.tour" },
  { to: "/technical", label: "Technical approach", tkey: "nav.technical" },
  { to: "/scalability", label: "Scalability", tkey: "nav.scalability" },
  { to: "/queue", label: "Live queue", tkey: "nav.queue" },
  { to: "/campaigns", label: "Campaigns", tkey: "nav.campaigns" },
  { to: "/monitor", label: "Site monitor", tkey: "nav.monitor" },
  { to: "/evidence", label: "Evidence", tkey: "nav.evidence" },
  { to: "/email", label: "Email analyzer", tkey: "nav.email" },
  { to: "/ledger", label: "Ledger", tkey: "nav.ledger" },
  { to: "/metrics", label: "Metrics", tkey: "nav.metrics" },
  { to: "/health", label: "System health", tkey: "nav.health" },
  { to: "/ops", label: "Ops log", tkey: "nav.ops" },
];

const KEY_KIND = { org: "Organisation key", demo: "Demo key (read-only)", admin: "Admin key", superadmin: "Super admin session" } as const;

/** The organisation is pinned at the top and always visible: tenant isolation is a core claim of the product. */
export function OrgIndicator() {
  const { data, state } = useStatus();
  return (
    <section aria-label="Current organisation" style={{ padding: 16, borderBottom: "1px solid var(--hairline-firm)", background: "var(--paper)" }}>
      <p className="t-label">Organisation</p>
      {data ? (
        <>
          <p className="t-section" data-testid="org-name" style={{ marginTop: 4, overflowWrap: "anywhere" }}>{data.org.name}</p>
          <p className="t-meta mono">{data.org.slug}</p>
          <p className="t-meta">{KEY_KIND[data.key_kind] ?? data.key_kind}</p>
        </>
      ) : (
        <p className="t-meta" style={{ marginTop: 4 }}>
          {state.kind === "error" ? "Organisation unavailable: the status request failed." : "Loading organisation"}
        </p>
      )}
      <div style={{ marginTop: 8 }}>
        <Button size="sm" onClick={() => setKey(null)} title="Sign out. To use another organisation, sign in with its key.">Sign out</Button>
      </div>
    </section>
  );
}

export function LeftRail() {
  const { t } = useT();
  return (
    <aside className="rail">
      <OrgIndicator />
      <nav aria-label="Pages" style={{ paddingTop: 8 }}>
        {NAV.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} className="nav-link">{t(n.tkey)}</NavLink>
        ))}
      </nav>
      <p className="t-meta" style={{ marginTop: "auto", padding: 16 }}>QCertChain</p>
    </aside>
  );
}
