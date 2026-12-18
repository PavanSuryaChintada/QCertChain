import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "../components/Button";
import { Dropdown } from "../components/Dropdown";
import { PageHeader, Section } from "../components/Page";
import { Table, type Column } from "../components/Table";
import { HelpButton } from "../help/HelpPanel";
import { api, CATEGORIES, categoryLabel, toApiError, type AuditItem, type Category, type NewOrg, type OrgKeys, type SuperOrg } from "../lib/api";
import { setKey } from "../lib/auth";
import { fmtDateTime } from "../lib/format";

/** The pipeline organisation: live candidates are confirmed on its behalf, so it cannot be deactivated. */
const PIPELINE_ORG = "org1";

function KeyLine({ label, value }: { label: string; value: string | null }) {
  return (
    <div style={{ marginTop: 8 }}>
      <p className="t-label">{label}</p>
      <p className="mono" style={{ marginTop: 4, overflowWrap: "anywhere", userSelect: "all" }}>
        {value ?? "Not stored. Rotate to issue a new one."}
      </p>
    </div>
  );
}

function OrgRow({ o, keys, onKeys, onOpen, onRotate, onDeactivate }: {
  o: SuperOrg; keys?: OrgKeys; onKeys: () => void; onOpen: () => void;
  onRotate: (kind: "org" | "demo") => void; onDeactivate: () => void;
}) {
  return (
    <section className="panel panel-body" style={{ marginTop: 8 }}>
      <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
        <div style={{ minWidth: 220, flex: 1 }}>
          <p style={{ fontWeight: 500 }}>{o.name}</p>
          <p className="t-meta">
            <span>{categoryLabel(o.category)}</span> · <span className="mono">{o.slug}</span> · {o.active ? "active" : "deactivated"}
            {o.created_at && <> · created {fmtDateTime(o.created_at)}</>} · {o.live_keys} live keys
          </p>
          <p className="t-meta">
            {o.campaigns > 0 ? `${o.campaigns} campaign${o.campaigns === 1 ? "" : "s"}` : "Setting up: seeding its demo campaign"}
            {" · "}chain {o.chain}
          </p>
        </div>
        {o.active && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <Button size="sm" variant="primary" iconLabel={`Open console as ${o.name}`} onClick={onOpen}>Open console</Button>
            <Button size="sm" iconLabel={`Show keys of ${o.name}`} onClick={onKeys}>Keys</Button>
            <Button size="sm" iconLabel={`Rotate the full key of ${o.name}`} onClick={() => onRotate("org")}>Rotate full key</Button>
            <Button size="sm" iconLabel={`Rotate the read-only key of ${o.name}`} onClick={() => onRotate("demo")}>Rotate read-only key</Button>
            <Button size="sm" variant="ghost" iconLabel={`Deactivate ${o.name}`} onClick={onDeactivate} disabled={o.slug === PIPELINE_ORG}
                    disabledReason="Live candidates are confirmed on its behalf, so it stays active.">Deactivate</Button>
          </div>
        )}
      </div>
      {keys && (
        <div style={{ marginTop: 8 }}>
          <KeyLine label="Full key (share privately)" value={keys.org_key} />
          <KeyLine label="Read-only key (shown on the sign-in page)" value={keys.demo_key} />
        </div>
      )}
    </section>
  );
}

const ACTION_LABEL: Record<string, string> = {
  confirm_domain: "Confirmed a domain",
  report_status: "Changed takedown status",
  ledger_publish: "Published to the ledger",
  interdict: "Computed an interdiction",
};

/** The audit trail (R4): every critical analyst action, newest first. Admin-only — analysts cannot read it back. */
function AuditLog() {
  const audit = useQuery({ queryKey: ["audit"], queryFn: ({ signal }) => api.audit(signal), retry: 1, refetchInterval: 15_000 });
  const columns: Column<AuditItem>[] = [
    { key: "at", header: "Time", width: 170, render: (r) => fmtDateTime(r.at) },
    { key: "org", header: "Organisation", width: 160, render: (r) => r.org_name ?? "platform" },
    { key: "actor", header: "Role", width: 90, render: (r) => (r.actor === "org" ? "analyst" : r.actor) },
    { key: "action", header: "Action", render: (r) => ACTION_LABEL[r.action] ?? r.action },
    { key: "target", header: "Target", mono: true, render: (r) => r.target ?? "—",
      title: (r) => r.target ?? undefined },
  ];
  return (
    <Section id="sec-audit" title="Audit log">
      <p className="prose ink-2" style={{ marginBottom: 12 }}>
        Every critical analyst action, newest first — who did it, when, and to what. Append-only; an analyst or
        read-only key cannot read this trail (403).
      </p>
      {audit.isLoading && <p className="t-meta">Loading the audit log</p>}
      {audit.error && <p className="t-meta">The audit log is unavailable: {toApiError(audit.error).problem.title}.</p>}
      {audit.data?.length === 0 && <p className="t-meta">No critical actions recorded yet.</p>}
      {audit.data && audit.data.length > 0 && (
        <Table label="Audit log" columns={columns} rows={audit.data} rowKey={(r) => r.id}
               density="compact" virtualizeAbove={200} maxHeight="420px" />
      )}
    </Section>
  );
}

/** The platform panel (spec 2026-10-09 §8): rendered instead of an organisation's console for a super admin session. */
export function SuperAdminPage() {
  const qc = useQueryClient();
  // while an organisation is still being set up, look again every ten seconds
  const orgs = useQuery({ queryKey: ["superadmin-orgs"], queryFn: ({ signal }) => api.superOrgs(signal), retry: 1,
                          refetchInterval: (q) => (q.state.data?.some((o) => o.active && o.campaigns === 0) ? 10_000 : false) });
  const [name, setName] = useState("");
  const [category, setCategory] = useState<Category>("banking");
  const [brand, setBrand] = useState("");
  const needsBrand = category === "other" && !brand.trim();
  const [made, setMade] = useState<NewOrg | null>(null);
  const [shown, setShown] = useState<Record<string, OrgKeys>>({});
  const [error, setError] = useState<string | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["superadmin-orgs"] });
  const fail = (e: unknown) => setError(toApiError(e).problem.detail ?? toApiError(e).problem.title);

  const create = useMutation({
    mutationFn: () => api.createOrg(name.trim(), category, brand.trim()),
    onSuccess: (o) => { setMade(o); setName(""); setBrand(""); setError(null); void refresh(); },
    onError: fail,
  });
  const showKeys = async (slug: string) => {
    try { setShown({ ...shown, [slug]: await api.orgKeys(slug) }); } catch (e) { fail(e); }
  };
  const openAs = async (o: SuperOrg) => {
    try {
      const k = await api.orgKeys(o.slug);
      if (k.org_key) setKey(k.org_key);
      else setError(`The full key of ${o.name} is not stored. Rotate it first.`);
    } catch (e) { fail(e); }
  };
  const rotate = async (o: SuperOrg, kind: "org" | "demo") => {
    try { await api.rotateKey(o.slug, kind); await showKeys(o.slug); void refresh(); } catch (e) { fail(e); }
  };
  const deactivate = async (o: SuperOrg) => {
    try { await api.deactivateOrg(o.slug); void refresh(); } catch (e) { fail(e); }
  };
  const signOut = async () => {
    try { await api.logout(); } catch { /* the session expires on its own in any case */ }
    setKey(null);
  };

  return (
    <>
      <header className="topbar" style={{ left: 0 }}>
        <span style={{ fontWeight: 500 }}>QCertChain platform</span>
        <div style={{ marginLeft: "auto", display: "flex", gap: 16, alignItems: "center" }}>
          <span className="t-meta">Super admin</span>
          <Button size="sm" onClick={signOut}>Sign out</Button>
          <HelpButton entryKey="superadmin" />
        </div>
      </header>
      <main className="main" style={{ marginLeft: 0 }}>
        <div className="content">
          <PageHeader title="Organisations" meta="Create an organisation for any sector. It signs in with its own key and sees only its own data." />
          {error && <p className="stale-bar" role="alert">{error}</p>}
          <Section id="sec-new-org" title="New organisation">
            <form style={{ display: "flex", gap: 8, alignItems: "flex-end", flexWrap: "wrap" }}
                  onSubmit={(e) => { e.preventDefault(); if (name.trim().length >= 2 && !needsBrand) create.mutate(); }}>
              <div style={{ flex: 1, minWidth: 240 }}>
                <label htmlFor="org-name" className="t-label">Organisation name</label>
                <input id="org-name" className="input" style={{ width: "100%", marginTop: 4 }} value={name}
                       placeholder="ShopSafe SOC" onChange={(e) => setName(e.target.value)} />
              </div>
              <Dropdown<Category> label="Category" value={category} onChange={setCategory} options={CATEGORIES} />
              <div style={{ minWidth: 180 }}>
                <label htmlFor="org-brand" className="t-label">Brand to imitate</label>
                <input id="org-brand" className="input" style={{ width: "100%", marginTop: 4 }} value={brand}
                       placeholder={category === "other" ? "Required, e.g. Swiggy" : "Optional"} onChange={(e) => setBrand(e.target.value)} />
              </div>
              <Button type="submit" variant="primary" disabled={name.trim().length < 2 || needsBrand || create.isPending}
                      disabledReason={needsBrand ? "Category Other needs a brand for its demo campaign to imitate."
                                                 : "Type a name of at least two characters."}>Create organisation</Button>
            </form>
            <p className="prose ink-2" style={{ marginTop: 12 }}>
              A new organisation gets its own chain account and a seeded demo campaign imitating a brand of its sector
              (the first in the brand list, or the one you name), and receives its sector's live candidates.
            </p>
            {made && (
              <div className="panel panel-body" style={{ marginTop: 12 }} data-testid="new-org-keys">
                <p style={{ fontWeight: 500 }}>Keys for {made.name} ({categoryLabel(made.category)})</p>
                <KeyLine label="Full key (share privately)" value={made.org_key} />
                <KeyLine label="Read-only key (shown on the sign-in page)" value={made.demo_key} />
              </div>
            )}
          </Section>
          <Section id="sec-orgs" title="All organisations">
            {orgs.isLoading && <p className="t-meta">Loading organisations</p>}
            {orgs.error && <p className="t-meta">The organisation list is unavailable: {toApiError(orgs.error).problem.title}.</p>}
            {orgs.data?.map((o) => (
              <OrgRow key={o.slug} o={o} keys={shown[o.slug]} onKeys={() => showKeys(o.slug)} onOpen={() => openAs(o)}
                      onRotate={(k) => rotate(o, k)} onDeactivate={() => deactivate(o)} />
            ))}
          </Section>
          <AuditLog />
        </div>
      </main>
    </>
  );
}
