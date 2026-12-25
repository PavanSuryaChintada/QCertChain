import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, toApiError, type CanaryLogin, type Complaint, type DomainDetail as D, type Signal } from "../lib/api";
import { fmtDateTime, sentence } from "../lib/format";
import { domainSeverity, useStatus } from "../lib/status";
import { useT } from "../lib/i18n";
import { useLiveQuery } from "../lib/viewState";
import { Drawer } from "../components/Drawer";
import { StatusIndicator } from "../components/StatusIndicator";
import { HashDisplay } from "../components/HashDisplay";
import { ReasonsTable } from "../components/ScoreBreakdown";
import { Button } from "../components/Button";
import { ViewStateView, errorCopy } from "../components/States";
import { useToast } from "../components/Toast";

/** Names for the signals whose generated name reads badly; the rest read as written. */
const SIGNAL_TEXT: Record<string, string> = {
  live_relay: "Live relay of the real brand page (reverse proxy)",
  cloaking: "Page changes with the visitor (cloaking)",
  scanner_traffic: "Decoy hits from known scanners (excluded)",
  clones_brand_page: "Copies the brand's real page",
  credentials_sent_observed: "Honey-token details we typed in were sent to another site",
  honeytoken_login_used: "Honey-token login was used",
  favicon_brand_match: "Uses the brand's own site icon",
  kit_dom_hash_match: "Same page build as a known phishing kit",
  title_impersonates_brand: "Page title names the brand",
  password_field_present: "Asks for a password",
  obfuscated_js: "Hides its script code",
  recently_registered: "Domain registered recently",
  issuer_is_free_ca: "Free, automatic certificate",
};
export const signalText = (n: string) => SIGNAL_TEXT[n] ?? sentence(n);

export function SignalGroups({ signals }: { signals: Signal[] }) {
  const groups = (["strong", "moderate", "weak"] as const).map((g) => ({ g, items: signals.filter((s) => s.strength === g) }));
  return (
    <div style={{ display: "grid", gap: 12 }}>
      {groups.map(({ g, items }) => (
        <div key={g}>
          <p className="t-label">{sentence(g)} ({items.length})</p>
          {items.length === 0 ? <p className="t-meta">None found.</p> : (
            <ul>
              {items.map((s, i) => (
                <li key={i} style={{ padding: "4px 0", borderBottom: "1px solid var(--hairline)" }}>
                  <span>{signalText(s.name)}</span>
                  <span className="mono t-meta" style={{ display: "block", overflowWrap: "anywhere" }}>{s.detail}</span>
                  {s.drop && <span className="t-meta" style={{ display: "block", overflowWrap: "anywhere" }}>Credentials go to <span className="mono">{s.drop}</span></span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}

/** The gate stated explicitly: "2 strong required - N found". */
export function Gate({ strong }: { strong: number }) {
  return (
    <p className="t-data" data-testid="gate">
      2 strong required - {strong} found{strong >= 2 ? " (gate passed)" : " (gate not passed)"}
    </p>
  );
}

function Screenshot({ path, alt }: { path: string; alt: string }) {
  const q = useQuery({ queryKey: ["artifact", path], queryFn: () => api.artifactBlobUrl(path), staleTime: Infinity, retry: false });
  if (q.isError) return <p className="t-meta">The screenshot could not be loaded ({errorCopy(toApiError(q.error), "the screenshot")}).</p>;
  if (!q.data) return <div style={{ height: 192, background: "var(--sunken)" }} aria-label="Loading screenshot" />;
  return <img src={q.data} alt={alt} style={{ width: "100%", border: "1px solid var(--hairline)" }} />;
}

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <tr><th scope="row">{k}</th><td>{children}</td></tr>;
}

/** "+18s" / "+3m" / "+2h" from the certificate first being seen, so the trail reads as a timeline. */
function elapsed(fromISO: string, toISO: string): string {
  const ms = new Date(toISO).getTime() - new Date(fromISO).getTime();
  if (!isFinite(ms) || ms < 0) return "";
  const s = Math.round(ms / 1000);
  if (s < 90) return `+${s}s`;
  const m = Math.round(s / 60);
  return m < 90 ? `+${m}m` : `+${Math.round(m / 60)}h`;
}

/** The whole pipeline for one domain, in order: each stage, when it happened and its result, so a reviewer can audit
 *  the verdict step by step. The proof for each row is the matching section below; this is the index to it. */
function AuditTrail({ d }: { d: D }) {
  const c = d.confirmation;
  const bundleId = d.evidence_bundle_id;
  // Only the sealed-evidence timestamps live on the bundle; everything else is already on the domain.
  const b = useQuery({ queryKey: ["bundle", bundleId], queryFn: ({ signal }) => api.evidence(bundleId!, signal),
                       enabled: !!bundleId, staleTime: 10000 });
  const e = d.enrichment;
  const rows: { step: string; at: string | null; result: string; done: boolean }[] = [
    { step: "Caught in Certificate Transparency", at: d.first_seen, done: true,
      result: e?.cert_issuer ? `certificate logged, issued by ${e.cert_issuer}` : "certificate logged, before any email was sent" },
    { step: "Triaged", at: d.first_seen, done: true,
      result: d.triage.score != null ? `score ${d.triage.score.toFixed(2)} vs threshold ${d.triage.threshold.toFixed(2)} → nominated` : "nominated" },
    { step: "Enriched", at: null, done: !!e,
      result: e ? `${e.ip_addresses.length} IP, ${e.nameservers.length} nameserver(s)${e.dom_hash ? ", kit hash recorded" : ""}` : "not enriched yet" },
    { step: "Confirmation gate", at: c?.confirmed_at ?? null, done: (c?.strong_count ?? 0) >= 2,
      result: c ? `${c.strong_count} of 2 independent strong signals${c.strong_count >= 2 ? " — gate passed" : " — not confirmed"}` : "not checked yet" },
    { step: "Evidence sealed", at: b.data?.created_at ?? null, done: !!b.data,
      result: bundleId ? (b.data ? "Merkle root sealed and Ed25519 signed" : b.isError ? "bundle could not be loaded" : "sealing…") : "no bundle yet" },
    { step: "Anchored on the ledger", at: b.data?.anchored_at ?? null, done: !!b.data?.anchored_tx,
      result: b.data?.anchored_tx ? "hash anchored on chain" : bundleId ? "queued for anchoring" : "—" },
    { step: "Case token", at: null, done: d.case_token_id != null,
      result: d.case_token_id != null ? `issued, token #${d.case_token_id}` : "—" },
    { step: "Campaign and takedown", at: null, done: !!d.campaign_id,
      result: d.campaign_id ? "clustered into a campaign (open it above for the takedown plan)" : "not yet in a campaign" },
  ];
  return (
    <section>
      <h3 className="t-section">Audit trail</h3>
      <p className="t-meta" style={{ marginBottom: 8 }}>Every stage of the pipeline for this domain, in order. Each row's proof is the matching section below.</p>
      <ol style={{ display: "grid", gap: 8 }}>
        {rows.map((r, i) => (
          <li key={i} style={{ display: "grid", gridTemplateColumns: "20px 1fr auto", gap: 8, alignItems: "baseline",
                               paddingBottom: 8, borderBottom: "1px solid var(--hairline)" }}>
            <span className="t-meta mono">{i + 1}</span>
            <span>
              <span className="t-data" style={{ color: r.done ? "var(--ink)" : "var(--ink-3)" }}>{r.step}</span>
              <span className="t-meta" style={{ display: "block", overflowWrap: "anywhere" }}>{r.result}</span>
            </span>
            <span className="t-meta mono">{r.at ? elapsed(d.first_seen, r.at) : ""}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

const CANARY_STATUS: Record<CanaryLogin["status"], string> = {
  minted: "being typed in", injected: "typed in and submitted", failed: "not typed in",
};

/** How one honey token became evidence, in the order it happened (owner request 2026-12-26). */
function HowItWasDone({ k, name }: { k: CanaryLogin; name: string }) {
  const sent = k.sent_to.length > 0;
  return (
    <ol className="t-meta" style={{ display: "grid", gap: 4, marginTop: 8, paddingLeft: 16, listStyle: "decimal" }} data-testid="honeytoken-steps" aria-label="How this honey token was done">
      <li><strong>Made up.</strong> A unique fake person: a username and password, and for sign-up forms a name, an
        <span className="mono"> @example.com</span> email and a phone number. Only a keyed hash is kept.</li>
      <li><strong>Typed in once.</strong> Our headless browser opened <span className="mono">{name}</span>, opened its
        login or registration form and submitted it at <span className="mono">{fmtDateTime(k.injected_at ?? k.minted_at)}</span>.</li>
      <li><strong>Watched where it went.</strong> {sent
        ? <>The page sent it to <span className="mono" style={{ overflowWrap: "anywhere" }}>{k.sent_to.join(", ")}</span>,
            {" "}a server the brand does not own.</>
        : "The page sent it nowhere we could see, so this is not evidence on its own."}</li>
      <li><strong>Added to the proof.</strong> {sent
        ? "The page was re-checked; this counts as one strong proof, and only beside a second one from the page itself. The record of what was sent is sealed in the evidence bundle (honeytoken_logins.json)."
        : "Nothing was added to the proof."}</li>
      <li><strong>Watched for use.</strong> If the attacker tries the fake login at our trap, or a bank asks us about
        it, the use is listed below with its time and source.</li>
    </ol>
  );
}

/** P9: a unique fake login typed once into a confirmed page, on a person's request; then every use of it. */
function HoneyTokens({ d }: { d: D }) {
  const toast = useToast();
  const qc = useQueryClient();
  const [asking, setAsking] = useState(false);
  const readOnly = useStatus().data?.key_kind === "demo";
  const list = useQuery({ queryKey: ["honeytokens", d.id], queryFn: ({ signal }) => api.honeytokens(d.id, signal),
                          refetchInterval: 15000, retry: false });
  const feed = useMutation({
    mutationFn: () => api.feedHoneytoken(d.id),
    onSuccess: (k) => {
      setAsking(false);
      toast(k.status === "injected"
        ? `Fed. The page sent it to ${k.sent_to.join(", ") || "no address we could see"}. Uses will show here.`
        : `Not fed: ${k.error ?? "the page could not be typed into"}.`);
      void qc.invalidateQueries({ queryKey: ["honeytokens", d.id] });
    },
    onError: (err) => { setAsking(false); toast(errorCopy(toApiError(err), "the honey token")); },
  });
  const drill = !!d.honeytoken_drill;
  const why = !(d.status === "confirmed" || (drill && d.status === "candidate"))
    ? "Only a confirmed phishing page (or a candidate on an owner's drill domain) can be fed a honey token."
    : d.source === "seed" ? "This is a synthetic demo domain: there is no live page to type into."
    : readOnly ? "The demo key is read-only." : null;
  const rows = list.data ?? [];
  return (
    <section data-testid="honeytokens">
      <h3 className="t-section">Honey tokens</h3>
      <p className="t-meta" style={{ marginBottom: 8 }}>
        A unique fake login, typed once into this page. When the attacker tries it at our trap (or the bank asks us
        about it), we learn the kit is live and which server harvests it. Only a keyed hash of the login is kept.
        {drill && " This is one of the owner's drill domains, so a candidate may be fed one."}
      </p>
      {why ? <p className="t-meta">{why}</p> : asking ? (
        <div className="panel" style={{ padding: 12, display: "grid", gap: 8 }} role="group" aria-label="Confirm the honey token">
          <p className="t-meta" style={{ color: "var(--ink)" }}>
            This types a new fake username and password into <span className="mono">{d.name}</span> once and submits
            it. The page will see this computer's IP address. Nothing else on the page is touched and no report is sent.
          </p>
          <div style={{ display: "flex", gap: 8 }}>
            <Button size="sm" variant="primary" onClick={() => feed.mutate()} disabled={feed.isPending}>
              {feed.isPending ? "Typing it in…" : "Type it in once"}</Button>
            <Button size="sm" onClick={() => setAsking(false)} disabled={feed.isPending}>Cancel</Button>
          </div>
        </div>
      ) : <Button size="sm" onClick={() => setAsking(true)}>Feed a honey token</Button>}
      {rows.length > 0 && (
        <ol style={{ display: "grid", gap: 12, marginTop: 12 }}>
          {rows.map((k) => (
            <li key={k.id} style={{ paddingBottom: 8, borderBottom: "1px solid var(--hairline)" }}>
              <p className="t-data">{fmtDateTime(k.minted_at)}: {CANARY_STATUS[k.status]}</p>
              {k.status === "injected" && <HowItWasDone k={k} name={d.name} />}
              {k.error && <p className="t-meta">{k.error}</p>}
              {k.status === "injected" && (k.events.length === 0
                ? <p className="t-meta">Not used yet.</p>
                : (
                  <ul style={{ display: "grid", gap: 4, marginTop: 4 }} aria-label="Uses of this honey token">
                    {k.events.map((e) => (
                      <li key={e.event_sha256} className="t-meta">
                        Used <span className="mono">{fmtDateTime(e.occurred_at)}</span> {e.via === "trap" ? "at our trap" : "at the bank (check API)"}
                        {e.source_ip && <> from <span className="mono">{e.source_ip}</span></>}
                        {e.exact_password ? ", exact password" : ", username only"}
                        {e.signed ? "; signed" : "; unsigned"} <HashDisplay value={e.event_sha256} label="event hash" />
                      </li>
                    ))}
                  </ul>
                ))}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

/** The verdict in one sentence, for someone who has never seen the product. */
function verdictLine(d: D): string {
  const strong = d.confirmation?.strong_count ?? 0;
  if (d.status === "confirmed") return "Confirmed phishing: two independent strong proofs were found on the page.";
  if (d.status === "dismissed") return "Checked: no phishing found on the page.";
  if (d.status === "unreachable") return "Could not check yet: the page did not load. It is tried again on a schedule.";
  if (!d.confirmation) return "Suspicious by name only. The page has not been checked yet.";
  return strong === 1 ? "Suspicious: one strong proof found, a second independent one is needed. Not verified yet."
    : "Suspicious by name. No strong proof on the page yet. Not verified.";
}

function siteLine(d: D): string {
  if (d.site_up == null) return "Not re-checked yet. Confirmed sites are re-checked every 6 hours, the others every 24 hours.";
  if (d.site_up) return `Online at the last re-check, ${fmtDateTime(d.site_checked_at)}.`;
  return `Offline since ${fmtDateTime(d.site_down_since ?? d.site_checked_at)} (last re-check ${fmtDateTime(d.site_checked_at)}). The verdict and its evidence are kept.`;
}

/** File the generated report with the SIMULATED desk, or show where its ticket is. Confirmed domains only. */
function ComplaintAction({ d }: { d: D }) {
  const toast = useToast();
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["complaints"], queryFn: ({ signal }) => api.complaints(signal), staleTime: 10000 });
  const mine = list.data?.find((c: Complaint) => c.bundle_id === d.evidence_bundle_id);
  const file = useMutation({
    mutationFn: () => api.fileComplaint(d.evidence_bundle_id!),
    onSuccess: (c) => { toast(`Complaint ${c.ticket_id} filed with the simulated desk. Nothing was sent outside.`); qc.invalidateQueries({ queryKey: ["complaints"] }); },
    onError: (err) => toast(errorCopy(toApiError(err), "the complaint")),
  });
  if (d.status !== "confirmed" || !d.evidence_bundle_id) return null;
  return mine ? (
    <p className="t-meta">Complaint <Link to="/complaints" className="link mono">{mine.ticket_id}</Link>: {mine.label} <span className="ink-3">(simulated desk)</span></p>
  ) : (
    <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
      <Button size="sm" variant="primary" onClick={() => file.mutate()} disabled={file.isPending}>File complaint</Button>
      <span className="t-meta">Hands the generated report to a simulated abuse desk so you can track it. Nothing is sent outside.</span>
    </div>
  );
}

export function ProofCard({ d }: { d: D }) {
  const c = d.confirmation;
  const strong = c?.signals.filter((s) => s.strength === "strong") ?? [];
  const support = c?.signals.filter((s) => s.strength === "moderate") ?? [];
  const n = Math.min(c?.strong_count ?? 0, 2);
  return (
    <section className="proof" aria-label="Proof summary" data-testid="proof" data-status={d.status}>
      <div className="proof-head">
        <p style={{ fontWeight: 600, maxWidth: 560 }}>{verdictLine(d)}</p>
        <span style={{ display: "inline-flex", gap: 8, alignItems: "center" }}>
          <span className="proof-meter" aria-hidden="true"><span className={n >= 1 ? "on" : ""} /><span className={n >= 2 ? "on" : ""} /></span>
          <span className="t-meta mono">{c?.strong_count ?? 0} of 2 strong</span>
        </span>
      </div>
      {d.honeytoken_drill && (
        <p style={{ padding: "8px 16px 0" }}><span className="tag tag-drill">Drill site · owner verified</span>{" "}
          <span className="t-meta">You built this look-alike for testing. The crawler's own verdict above is shown unchanged.</span></p>
      )}
      <ul className="proof-list">
        {strong.map((s, i) => (
          <li key={i}><span className="t-label">Strong</span>
            <span>{signalText(s.name)}<span className="mono t-meta" style={{ display: "block", overflowWrap: "anywhere" }}>{s.detail}</span></span></li>
        ))}
        {support.length > 0 && (
          <li><span className="t-label">Supporting</span><span>{support.map((s) => signalText(s.name)).join(" · ")}</span></li>
        )}
        {!c && <li><span className="t-label">Name</span><span>Flagged because the name looks like a brand. A name alone never confirms.</span></li>}
        <li><span className="t-label">Site</span><span>{siteLine(d)}</span></li>
      </ul>
      <div style={{ padding: "0 16px 12px" }}><ComplaintAction d={d} /></div>
    </section>
  );
}

export function DomainBody({ d }: { d: D }) {
  const toast = useToast();
  const { t } = useT();
  const sev = domainSeverity(d.status);
  const c = d.confirmation;
  const e = d.enrichment;
  const reconfirm = useMutation({
    mutationFn: () => api.reconfirm(d.id),
    onSuccess: () => toast("Re-check queued. The verdict updates when the page has been fetched again."),
    onError: (err) => toast(errorCopy(toApiError(err), "the re-check")),
  });
  return (
    <div style={{ display: "grid", gap: 24 }}>
      <div>
        <p className="t-data" style={{ overflowWrap: "anywhere", fontSize: 15, lineHeight: "20px" }}>{d.name}</p>
        <p className="t-meta" style={{ marginTop: 4 }}>
          Registrable domain <span className="mono">{d.etld1}</span>; source <span className="mono">{d.source}</span>; first seen <span className="mono">{fmtDateTime(d.first_seen)}</span>
        </p>
        <div style={{ marginTop: 8, display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
          <StatusIndicator severity={sev.severity} label={t("status." + d.status)} />
          {d.triage.score != null && (
            <span className="t-meta">Triage score <span className="t-data mono" style={{ color: "var(--ink)" }}>{d.triage.score.toFixed(2)}</span> / threshold <span className="mono">{d.triage.threshold.toFixed(2)}</span></span>
          )}
          {d.case_token_id != null && (
            <span className="t-meta" data-testid="case-token">Case token <span className="mono">#{d.case_token_id}</span>
              {d.case_token_tx && <> <HashDisplay value={d.case_token_tx} label="case token transaction" /></>}</span>
          )}
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 12, flexWrap: "wrap" }}>
          <Button size="sm" onClick={() => reconfirm.mutate()} disabled={reconfirm.isPending}>Re-check the page</Button>
          {d.campaign_id && <Link className="btn btn-sm" to={`/campaigns/${encodeURIComponent(d.campaign_id)}`}>Open campaign</Link>}
          {d.evidence_bundle_id && <Link className="btn btn-sm" to={`/evidence/${encodeURIComponent(d.evidence_bundle_id)}`}>Open evidence</Link>}
          {d.evidence_bundle_id && <Link className="btn btn-sm" to={`/evidence/${encodeURIComponent(d.evidence_bundle_id)}`}>Takedown report</Link>}
        </div>
      </div>
      <ProofCard d={d} />
      {c?.screenshot_url && (
        <figure style={{ margin: 0 }}>
          <h3 className="t-section">Screenshot</h3>
          <p className="t-meta" style={{ marginBottom: 8 }}>
            {d.source === "seed"
              ? "Rendered from the captured kit page — a synthetic demo campaign, not a live fetch; a faithful render of the dom.html in the evidence bundle."
              : "The suspicious page as our gate fetched it — captured and observed only; no form was touched."}
          </p>
          <Screenshot path={c.screenshot_url} alt={`Screenshot of ${d.name}`} />
        </figure>
      )}
      <AuditTrail d={d} />
      <section>
        <h3 className="t-section">Triage reasons</h3>
        <p className="t-meta" style={{ marginBottom: 8 }}>{d.triage.provenance === "rules" ? "Hand-set rule weights" : "Trained model"}. Triage only nominates; it never confirms.</p>
        <ReasonsTable reasons={d.triage} />
      </section>
      <section>
        <h3 className="t-section">Confirmation signals</h3>
        {c ? (
          <>
            <Gate strong={c.strong_count} />
            <div style={{ marginTop: 8 }}><SignalGroups signals={c.signals} /></div>
          </>
        ) : <p className="t-meta">Not checked yet. The page is fetched and checked once the domain reaches the confirmation queue.</p>}
      </section>
      {d.platform && (
        <section>
          <h3 className="t-section">Hosting platform</h3>
          <p className="t-meta" style={{ marginBottom: 8 }}>This site is one resource on a shared platform. The takedown target is the resource; the platform's host and IP addresses serve unrelated customers and are not targets.</p>
          <table className="kv">
            <tbody>
              <Row k="Platform">{d.platform.platform}</Row>
              <Row k="Resource id"><span className="mono">{d.platform.resource_id}</span></Row>
              <Row k="Report to (a person submits it)"><span className="mono" style={{ overflowWrap: "anywhere" }}>{d.platform.abuse_route}</span></Row>
            </tbody>
          </table>
        </section>
      )}
      <section>
        <h3 className="t-section">First-sighting evidence</h3>
        {d.first_sighting ? (
          <>
            <p className="t-meta" style={{ marginBottom: 8 }}>Saved and signed on the first look, so the evidence survives if the site goes offline. Kept on disk; it is not a verdict and nothing was sent.</p>
            <table className="kv">
              <tbody>
                <Row k="Collected"><span className="mono">{fmtDateTime(d.first_sighting.collected_at)}</span></Row>
                <Row k="Merkle root"><HashDisplay value={d.first_sighting.root} label="first-sighting root" /></Row>
                <Row k="Artifacts"><span className="mono">{d.first_sighting.artifacts.join(", ") || "–"}</span>{d.first_sighting.partial && " (partial)"}</Row>
              </tbody>
            </table>
          </>
        ) : <p className="t-meta">{d.status === "confirmed"
            ? "Not needed: the domain was confirmed while the page was up, and its evidence bundle holds the page."
            : "None saved yet. It is taken the first time the page loads during a confirmation attempt."}</p>}
      </section>
      <HoneyTokens d={d} />
      <section>
        <h3 className="t-section">Enrichment</h3>
        {e ? (
          <>
            {e.partial && <p className="t-meta">Partial: {Object.entries(e.errors ?? {}).map(([k, v]) => `${k} (${v})`).join("; ")}</p>}
            <table className="kv" style={{ marginTop: 8 }}>
              <tbody>
                <Row k="IP addresses"><span className="mono">{e.ip_addresses.join(", ") || "–"}</span></Row>
                <Row k="ASN"><span className="mono">{e.asn ? `AS${e.asn}` : "–"}</span>{e.asn_name && ` ${e.asn_name}`}</Row>
                <Row k="Country"><span className="mono">{e.country ?? "–"}</span></Row>
                <Row k="Nameservers"><span className="mono">{e.nameservers.join(", ") || "–"}</span></Row>
                <Row k="Registrar">{e.registrar ?? "–"}</Row>
                <Row k="Registered"><span className="mono">{fmtDateTime(e.registered_at)}</span></Row>
                <Row k="Certificate issuer">{e.cert_issuer ?? "–"}</Row>
                <Row k="Kit hash"><HashDisplay value={e.dom_hash} label="kit hash" /></Row>
                <Row k="Favicon hash"><HashDisplay value={e.favicon_hash} label="favicon hash" /></Row>
              </tbody>
            </table>
          </>
        ) : <p className="t-meta">Not enriched yet.</p>}
      </section>
    </div>
  );
}

/** Opened from any page with ?domain=<id>. */
export function DomainDrawer() {
  const [params, setParams] = useSearchParams();
  const raw = params.get("domain");
  const id = raw && /^\d+$/.test(raw) ? Number(raw) : null;
  const close = useCallback(() => {
    const next = new URLSearchParams(params);
    next.delete("domain");
    setParams(next);
  }, [params, setParams]);
  const q = useLiveQuery<D>({ queryKey: ["domain", id], queryFn: (s) => api.domain(id!, s), enabled: id !== null, isEmpty: () => false, staleTime: 10000 });
  return (
    <Drawer open={id !== null} onClose={close} title={q.data && q.data.id === id ? q.data.name : "Domain"}>
      <ViewStateView state={q.state} what="this domain" skeleton={<div style={{ height: 192, background: "var(--sunken)" }} aria-busy="true" />}
                     empty={null} onRetry={() => q.query.refetch()}>
        {(d) => <DomainBody d={d} />}
      </ViewStateView>
    </Drawer>
  );
}
