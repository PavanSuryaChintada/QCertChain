import { useRef, useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Button } from "../components/Button";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { Drawer } from "../components/Drawer";
import { HashDisplay } from "../components/HashDisplay";
import { LandingIcon } from "../components/LandingIcons";
import { PipelineDiagram } from "../components/PipelineDiagram";
import { SystemDesign } from "../components/SystemDesign";
import { SavedViewBanner } from "../components/SavedViewBanner";
import { useSavedView } from "../lib/snapshot";
import { AFTER, CONTRASTS, EVIDENCE, HERO, LIFELINE, LOG_ILLUSTRATION, OFFER, POSITIONING, ROADMAP, SECURITY, TIMING,
         TIMING_STEPS, type Item } from "../explain/landing";
import { CT_TO_CANDIDATE, MEASURED, type MeasuredStep } from "../explain/measured";
import { HelpButton } from "../help/HelpPanel";
import { api, CATEGORIES, toApiError, type Lookup, type PublicFeed, type PublicOrg } from "../lib/api";
import { setKey } from "../lib/auth";

const OFFER_ICONS = ["watch", "confirm", "campaign", "target", "seal", "network", "key"];
const SECURITY_ICONS = ["lock", "key", "chain", "hold", "gate"];
const VERDICT_LABEL = { passed: "passed", candidate: "candidate", confirmed: "confirmed" } as const;

/** The most characteristic thing in this world: the certificate log, with the system's decision on each line. Real
 *  certificates while the stream is up (owner decision 2026-10-10: candidate names arrive masked by the server);
 *  otherwise the labelled illustration, so the hosted page never looks broken when the laptop is off. */
function usePublicFeed(): PublicFeed | null {
  const feed = useQuery({ queryKey: ["public-certs"], queryFn: ({ signal }) => api.publicCerts(signal),
                          refetchInterval: 4000, retry: false });
  const f = feed.data;
  const up = f && Array.isArray(f.recent) && Array.isArray(f.candidates) && f.connection !== "down"
    && f.recent.length + f.candidates.length > 0;
  return up ? f : null;
}

function CertificateLog() {
  const f = usePublicFeed();
  return f ? <LiveLog feed={f} /> : <IllustratedLog />;
}

/** Top left of the hero: the running totals, large. Hidden until the stream has counted something. */
function HeroStats() {
  const f = usePublicFeed();
  return f ? <Totals feed={f} /> : null;
}

/** "Is this link safe?" for anyone: the domain's record, if we have one. A name match is never called phishing. */
export function HeroLookup() {
  const [text, setText] = useState("");
  const [res, setRes] = useState<{ kind: "ok"; r: Lookup } | { kind: "err"; msg: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try {
      setRes({ kind: "ok", r: await api.lookup(text.trim()) });
    } catch (err) {
      const a = toApiError(err);
      setRes({ kind: "err", msg: a.status === 0 ? "The checker is offline right now. Try again later."
        : a.status === 429 ? "Too many checks from here. Wait a minute." : a.problem.detail || "That did not look like a domain name." });
    } finally {
      setBusy(false);
    }
  };
  const date = (s: string | null) => (s ? new Date(s).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  return (
    <div>
      <form className="hero-search" role="search" onSubmit={submit}>
        <label htmlFor="hero-q" className="sr-only">Check a domain or link</label>
        <input id="hero-q" className="input" type="search" placeholder="Check a link, e.g. sbi-kyc-update.in" value={text}
               autoComplete="off" spellCheck={false} onChange={(e) => setText(e.target.value)} />
        <Button type="submit" disabled={busy || !text.trim()}>Check</Button>
      </form>
      {res && (
        <div className="hero-lookup" role="status" data-testid="lookup-result">
          {res.kind === "err" ? res.msg
            : !res.r.seen ? <><strong className="mono">{res.r.domain}</strong>: not in our records. We have not seen a certificate for it. That alone does not make it safe.</>
            : res.r.status === "confirmed" ? <><strong className="mono">{res.r.domain}</strong>: confirmed phishing{res.r.brand ? `, imitating ${res.r.brand}` : ""}. Verified on page evidence{res.r.confirmed_at ? ` on ${date(res.r.confirmed_at)}` : ""}. Do not enter any details there.</>
            : res.r.status === "dismissed" ? <><strong className="mono">{res.r.domain}</strong>: checked, no phishing found on its page.</>
            : <><strong className="mono">{res.r.domain}</strong>: flagged by name, not verified. The name looks like a brand's; its page has not shown proof of phishing. First seen {date(res.r.first_seen)}.</>}
        </div>
      )}
    </div>
  );
}

type LogView = "all" | "passed" | "candidates" | "campaigns";

function LiveLog({ feed }: { feed: PublicFeed }) {
  const saved = useSavedView();
  const mode = saved ? "Saved" : feed.mode === "replay" ? "Replay" : "Live";
  const [view, setView] = useState<LogView>("all");
  const [needle, setNeedle] = useState("");
  const has = (s: string) => !needle.trim() || s.toLowerCase().includes(needle.trim().toLowerCase());
  const recent = view === "all" || view === "passed" ? feed.recent.filter((r) => has(r.name)) : [];
  const candidates = view === "all" || view === "candidates" ? feed.candidates.filter((r) => has(r.name)) : [];
  const campaigns = view === "all" || view === "campaigns" ? (feed.campaigns ?? []).filter((c) => has(c.brands.join(" "))) : [];
  return (
    <figure className="ct-log ct-live" aria-label={`${mode}: certificates as they are logged, and the decision on each`}>
      <p className="ct-log-head"><span className="ct-mode">{mode}</span> Certificate Transparency log</p>
      <div className="ct-filter">
        <label htmlFor="ct-needle" className="sr-only">Filter the log</label>
        <input id="ct-needle" type="search" placeholder="Filter the log" value={needle} onChange={(e) => setNeedle(e.target.value)} />
        <div role="group" aria-label="Show">
          {(["all", "passed", "candidates", "campaigns"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>{v === "all" ? "All" : v[0].toUpperCase() + v.slice(1)}</button>
          ))}
        </div>
      </div>
      {recent.length + candidates.length + campaigns.length === 0 && <p className="ct-log-sub" style={{ paddingBottom: 8 }}>Nothing in the last few seconds matches. The log keeps moving.</p>}
      <ol className="ct-log-rows">
        {recent.map((r, i) => (
          <li key={r.name + r.ts} className="ct-row ct-passed" style={{ "--i": i } as CSSProperties}>
            <span className="ct-name">{r.name}</span>
            <span className="ct-chip ct-chip-passed">passed</span>
          </li>
        ))}
      </ol>
      {candidates.length > 0 && (
        <>
          <p className="ct-log-sub">Latest candidates</p>
          <ol className="ct-log-rows">
            {candidates.map((r, i) => (
              <li key={r.name + r.ts} className="ct-row ct-candidate" style={{ "--i": i } as CSSProperties}>
                <span className="ct-name">{r.name}</span>
                <span className="ct-chip ct-chip-candidate">candidate</span>
                <span className="ct-why">suspicious, not verified</span>
              </li>
            ))}
          </ol>
        </>
      )}
      {campaigns.length > 0 && (
        <>
          <p className="ct-log-sub">Active campaigns</p>
          <ol className="ct-log-rows">
            {campaigns.slice(0, 5).map((c, i) => (
              <li key={c.id} className="ct-row ct-confirmed" style={{ "--i": i } as CSSProperties}>
                <span className="ct-name">{c.brands.join(", ") || "unattributed"}</span>
                <span className="ct-chip ct-chip-confirmed">{c.domain_count} domains</span>
                <span className="ct-why">one coordinated campaign</span>
              </li>
            ))}
          </ol>
        </>
      )}
      <figcaption className="ct-log-caption">
        {mode === "Replay" ? "A captured stream played back." : "Real certificates, as they are logged."} Candidate
        names are partly hidden: a candidate is suspicious, not verified, and only evidence confirms.
      </figcaption>
    </figure>
  );
}

function hours(since: number, until: number = Date.now() / 1000): string {
  const h = Math.max(0, until - since) / 3600;
  return h < 1 ? `${Math.max(1, Math.round(h * 60))} min` : `${h.toFixed(1)} hours`;
}

/** Running counts from the stream (server-side, since `since`): how many certificates, and what came of them. */
function Totals({ feed }: { feed: PublicFeed }) {
  const saved = useSavedView();
  const modeLabel = saved ? "Saved" : feed.mode === "replay" ? "Replay" : "Live";
  const until = saved ? Date.parse(saved) / 1000 : undefined;
  const t = feed.totals;
  if (!t?.certs || !t.since) return null;
  const n = (x?: number) => (x ?? 0).toLocaleString("en-IN");
  return (
    <div data-testid="ct-totals" className="hero-stats" aria-label={`${modeLabel} totals`}>
      <p className="hero-stats-head"><span className="ct-mode">{modeLabel}</span> Since the stream started</p>
      <dl className="ct-totals">
        <div><dt>Certificates checked</dt><dd>{n(t.certs)}</dd></div>
        <div><dt>In</dt><dd>{hours(t.since, until)}</dd></div>
        <div><dt>Candidates</dt><dd>{n(t.candidates)}</dd></div>
        <div><dt>Confirmed</dt><dd>{n(t.confirmed)}</dd></div>
      </dl>
      <p className="ct-totals-rate">{feed.certs_per_sec.toFixed(0)} certs/s now · {n(t.names)} names checked</p>
    </div>
  );
}

function IllustratedLog() {
  return (
    <figure className="ct-log" aria-label="Illustration: certificates arriving and the decision on each">
      <p className="ct-log-head">Certificate Transparency log</p>
      <ol className="ct-log-rows">
        {LOG_ILLUSTRATION.map((r, i) => (
          <li key={r.name} className={"ct-row ct-" + r.verdict} style={{ "--i": i } as CSSProperties}>
            <span className="ct-name">{r.name}</span>
            <span className={"ct-chip ct-chip-" + r.verdict}>{VERDICT_LABEL[r.verdict]}</span>
            <span className="ct-why">{r.why}</span>
          </li>
        ))}
      </ol>
      <figcaption className="ct-log-caption">Illustration with fictitious names. A candidate is suspicious, not verified; only evidence confirms.</figcaption>
    </figure>
  );
}

type ContrastText = { usual: string; ours: string };

function Block({ id, title, intro, contrast, children }:
  { id: string; title: string; intro?: string; contrast?: ContrastText; children: ReactNode }) {
  return (
    <section className="landing-block" aria-labelledby={id}>
      <h2 id={id} className="landing-h2">{title}</h2>
      {intro && <p className="prose ink-2 landing-intro">{intro}</p>}
      {children}
      {contrast && <Contrast c={contrast} />}
    </section>
  );
}

/** Why the approach differs: the usual way beside ours. A difference of method, never a speed race. */
function Contrast({ c }: { c: ContrastText }) {
  return (
    <div className="contrast" role="group" aria-label="The usual approach and QCertChain">
      <div className="contrast-usual"><p className="contrast-label">The usual approach</p><p>{c.usual}</p></div>
      <div className="contrast-ours"><p className="contrast-label">QCertChain</p><p>{c.ours}</p></div>
    </div>
  );
}

function timingMeta(m: MeasuredStep): string[] {
  return [
    m.p95 && `95% within ${m.p95}`,
    m.slowest && `slowest ${m.slowest}`,
    m.n && `${m.n} ${m.unit}`,
    m.stat === "p95" && "95th percentile of the request, measured by the API latency run",
    m.at && `measured ${m.at}`,
  ].filter((x): x is string => Boolean(x));
}

/** Every number here is generated from reports/metrics.json (explain/measured.ts); the words come from landing.ts. */
function Timing() {
  return (
    <>
      {CT_TO_CANDIDATE && (
        <p className="timing-summary">
          <span className="timing-summary-num">{CT_TO_CANDIDATE.value}</span>
          <span>median from a certificate being logged to a stored candidate ({CT_TO_CANDIDATE.n} domains),
            {" "}{CT_TO_CANDIDATE.relay} of it before the certificate reaches us.</span>
        </p>
      )}
      <ol className="timing">
        {MEASURED.map((m) => (
          <li key={m.id} className={m.id === "relay" ? "timing-step timing-outside" : "timing-step"} data-testid={`timing-${m.id}`}>
            <div className="timing-value">
              <span className="timing-num">{m.value}</span>
              <span className="timing-stat">{m.stat === "p95" ? "95% within" : "median"}</span>
            </div>
            <div>
              <p className="landing-step-title">
                {TIMING_STEPS[m.id].title}
                {m.id === "relay" && <span className="landing-tag">Outside our code</span>}
              </p>
              <p className="ink-2">{TIMING_STEPS[m.id].text}</p>
              {m.unreachable && (
                <p className="ink-2">{m.unreachable} live candidates had pages that could not be reached, which settle quickly.</p>
              )}
              <p className="timing-meta">{timingMeta(m).join("; ")}</p>
            </div>
          </li>
        ))}
      </ol>
    </>
  );
}

/** Unordered capabilities: no numbers, because they are not a sequence. */
function Items({ items, icons, tag }: { items: Item[]; icons?: string[]; tag?: string }) {
  return (
    <dl className={"landing-items" + (tag ? " landing-items-later" : "")}>
      {items.map((i, n) => (
        <div key={i.title} className="landing-item">
          <dt>{icons && <span className="landing-icon-box"><LandingIcon name={icons[n]} /></span>}{i.title}{tag && <span className="landing-tag">{tag}</span>}</dt>
          <dd className="ink-2">{i.text}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A real sequence: numbered. The evidence steps read as a chain, each block linked to the next. */
function Steps({ items, chain = false }: { items: Item[]; chain?: boolean }) {
  return (
    <ol className={chain ? "landing-chain" : "landing-steps"}>
      {items.map((i) => (
        <li key={i.title}>
          <p className="landing-step-title">{i.title}</p>
          <p className="ink-2">{i.text}</p>
        </li>
      ))}
    </ol>
  );
}

/** The thesis section, directly under the hero: where NOT to use AI. Every figure is the project's own measured
 *  result (reports/metrics.json / MODELS.md §0) — nothing invented. The example IP is RFC 5737 documentation space. */
function WhereNotToUseAI() {
  return (
    <section className="landing-block" aria-labelledby="not-ai">
      <h2 id="not-ai" className="landing-h2">Real engineering is knowing where not to use AI</h2>
      <p className="prose ink-2 landing-intro">
        Everyone reaches for a classifier. At the scale of the certificate firehose, a classifier on its own is the
        wrong tool — and the arithmetic says so before a single model is trained.
      </p>
      <p className="timing-summary">
        <span className="timing-summary-num">~200</span>
        <span>legitimate businesses wrongly flagged every minute — even from a 99.9%-accurate model. The stream is
          ~200,000 certificates a minute at roughly 0.1% phishing, so ~199,800 are genuine; one in a thousand wrong
          is ~200 false accusations a minute. No amount of training fixes a base rate.</span>
      </p>
      <h3 className="landing-step-title">We built the model, measured it, and rejected it</h3>
      <p className="prose ink-2">
        A trained scorer on domain-name features reached only 8–11% precision and 21–32% recall at the real base
        rate — and it missed <span className="mono">icicibannk-login.top</span> while flagging the genuine
        {" "}<span className="mono">netbanking.hdfcbank.com</span>. A domain name carries about 0.8 AUC of signal
        and no more. And an accusation against a real company has to be defensible: “this page posts your password
        to <span className="mono">203.0.113.4</span>, which is not icicibank.com” holds up in an abuse report;
        “the model said 0.94” does not.
      </p>
      <h3 className="landing-step-title">So AI goes where it earns its place, and nowhere else</h3>
      <ol className="landing-steps">
        <li>
          <p className="landing-step-title">Triage — a cheap recall filter</p>
          <p className="ink-2">A fast, readable score over the name. Its only job is to miss nothing. It is
            deliberately not precise and it never accuses — it nominates candidates.</p>
        </li>
        <li>
          <p className="landing-step-title">The evidence gate — where precision is made</p>
          <p className="ink-2">We fetch the page and require two independent strong proofs: a password posted to a
            foreign origin, a cloned kit, a matching favicon. Benign pages don’t carry two proofs, so the verdict is
            near-perfect precision built from facts — not a probability.</p>
        </li>
      </ol>
      <Contrast c={{
        usual: "Score every URL with a model and trust a threshold — then drown analysts in false positives at firehose scale.",
        ours: "A cheap recall filter, then a hard evidence gate. Precision comes from proof you can paste into an abuse report, not from a guess.",
      }} />
    </section>
  );
}

/** How the system scales, in the language of the usual scaling rules (a small slice of input drives most of the
 *  cost; read-heavy; keep headroom), mapped to what QCertChain actually does. Figures are design targets and
 *  measured values — no invented ratios. */
function HowWeScale() {
  return (
    <section className="landing-block" aria-labelledby="scale">
      <h2 id="scale" className="landing-h2">Built to scale: the work goes where it matters</h2>
      <p className="prose ink-2 landing-intro">
        Scaling here isn't a bigger server. It's the oldest rule in the book — a small slice of the input drives almost
        all the cost — so we spend heavy compute only on the few that matter, cache the hot set, and keep headroom for
        a spike.
      </p>
      <p className="timing-summary">
        <span className="timing-summary-num">1 in 1,000</span>
        <span>certificates is phishing — the ~0.1% base rate our whole funnel is built on (≈99.9% / 0.1%). The cheap
          triage stage absorbs the other 999 in sub-millisecond maths, so under 1% of the 200,000-per-minute firehose
          reaches the expensive browser gate (a few candidates a minute on our live capture). That's Pareto to the
          extreme — the vital few are a fraction of a percent, not the usual 20%.</span>
      </p>
      <ol className="landing-steps">
        <li>
          <p className="landing-step-title">Spend compute on the vital few</p>
          <p className="ink-2">~200,000 certificates a minute, but only ~0.1% are phishing. A name score that runs in
            well under a millisecond reads the whole firehose; only the suspicious sliver reaches the expensive
            page-rendering gate. The cost follows the signal, not the volume. Measured: ~1,840 certificates per second
            on one ingest process (≈110k/min) — a second process clears the full ~200k/min firehose.</p>
        </li>
        <li>
          <p className="landing-step-title">Cache the hot shared infrastructure</p>
          <p className="ink-2">A phishing campaign reuses the same hosting, nameservers and kit across hundreds of
            domains — a tiny set drives most of the lookups. We cache those, so repeated infrastructure is near-free.</p>
        </li>
        <li>
          <p className="landing-step-title">Read-heavy, so reads stay cheap</p>
          <p className="ink-2">Analysts and the public feed read far more than the pipeline writes. The public feed is
            cached and the whole console status arrives in one batched request every five seconds — reads scale by
            caching, not by hammering the database.</p>
        </li>
        <li>
          <p className="landing-step-title">Headroom, and a load valve</p>
          <p className="ink-2">A Redis queue decouples every stage, so a surge buffers instead of crashing. The one
            heavy stage — rendering a page in a browser — pools its browser (launched once, not per page) and runs as
            many stateless workers as needed; and the triage threshold is a dial to shed load before anything strains.</p>
        </li>
        <li>
          <p className="landing-step-title">To go bigger, you add — not rebuild</p>
          <p className="ink-2">Every stage is stateless and decoupled by the queue, so you grow whichever one is hot:
            more ingest processes (~1,840 certs/sec each) for a larger firehose, more triage cores (pure maths, linear),
            more confirmation workers behind the queue for more candidates, and read replicas for the read-heavy
            console. So a 2× or 10× target is adding workers, not a re-architecture — and the triage threshold tunes the
            ratio to whatever capacity you run.</p>
        </li>
      </ol>
      <Contrast c={{
        usual: "Scale by renting a bigger box and hoping the traffic fits — then fall over at the first spike.",
        ours: "A cheap filter up front, the hot set cached, a queue for headroom, and real compute spent only on the few suspicious pages.",
      }} />
    </section>
  );
}

/** Every organisation with its read-only key: one click to look, never to change. New ones appear as soon as the
 *  super admin creates them (GET /orgs/public). */
function TryTheConsole() {
  const orgs = useQuery({ queryKey: ["public-orgs"], queryFn: ({ signal }) => api.publicOrgs(signal), retry: false });
  const by = (c: string) => (orgs.data ?? []).filter((o) => o.category === c);
  return (
    <aside className="landing-side panel panel-body" aria-labelledby="try-title" id="try">
      <h2 id="try-title" className="t-section">Try the console</h2>
      <p className="prose ink-2" style={{ marginTop: 4 }}>
        Every organisation on the platform, with its read-only key. Open one to see its console: you can look, never change.
      </p>
      {orgs.isLoading && <p className="t-meta" style={{ marginTop: 12 }}>Loading organisations</p>}
      {orgs.error && <p className="t-meta" style={{ marginTop: 12 }}>The list is unavailable right now ({toApiError(orgs.error).problem.title}).</p>}
      {CATEGORIES.filter((c) => by(c.value).length > 0).map((c) => (
        <section key={c.value} style={{ marginTop: 16 }}>
          <h3 className="t-label">{c.label}</h3>
          {by(c.value).map((o: PublicOrg) => (
            <div key={o.slug} className="landing-org">
              <div style={{ minWidth: 0 }}>
                <p style={{ fontWeight: 500 }}>{o.name}</p>
                {o.demo_key ? <HashDisplay value={o.demo_key} label={o.name + " read-only key"} /> : <p className="t-meta">No read-only key yet</p>}
              </div>
              {o.demo_key && (
                <Button size="sm" variant="primary" iconLabel={"Sign in to " + o.name + " (read-only)"} onClick={() => setKey(o.demo_key)}>Open</Button>
              )}
            </div>
          ))}
        </section>
      ))}
      <p className="t-meta" style={{ marginTop: 16 }}>New organisations appear here as soon as the platform's super admin creates them.</p>
    </aside>
  );
}

/** One-click sample logins: every organisation's read-only key, each a single button. The fastest way in for a
 *  visitor — click and you are in that organisation's console (you can look, never change). */
function SampleLogins() {
  const orgs = useQuery({ queryKey: ["public-orgs"], queryFn: ({ signal }) => api.publicOrgs(signal), retry: false });
  const list = (orgs.data ?? []).filter((o) => o.demo_key);
  return (
    <div data-testid="sample-logins">
      <p className="t-label">Sample logins</p>
      <p className="prose ink-2" style={{ marginTop: 4 }}>Click an organisation to open its console, read-only. Nothing to type.</p>
      {orgs.isLoading && <p className="t-meta" style={{ marginTop: 12 }}>Loading organisations</p>}
      {orgs.error && <p className="t-meta" style={{ marginTop: 12 }}>The list is unavailable right now ({toApiError(orgs.error).problem.title}).</p>}
      <div style={{ display: "grid", gap: 8, marginTop: 12 }}>
        {list.map((o) => (
          <Button key={o.slug} variant="primary" iconLabel={`Open ${o.name} (read-only)`} onClick={() => setKey(o.demo_key!)}>
            Open {o.name}
          </Button>
        ))}
      </div>
    </div>
  );
}

// Local demo only: scripts/demo.py injects these into the :5180 build so the super admin signs in with one
// click on localhost. The public Vercel build never sets them, so there the fields stay empty — no creds shipped.
const SA_EMAIL = import.meta.env.VITE_SA_EMAIL as string | undefined;
const SA_PW = import.meta.env.VITE_SA_PASSWORD as string | undefined;

function SuperAdminSignIn() {
  const [email, setEmail] = useState(SA_EMAIL ?? "");
  const [password, setPassword] = useState(SA_PW ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setKey((await api.superLogin(email.trim(), password)).token);
    } catch (err) {
      const p = toApiError(err).problem;
      setError(p.detail ?? p.title);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="landing-form" onSubmit={submit}>
      <p className="prose ink-2">For the platform's operator. Organisations open their console from Try the console.</p>
      <label htmlFor="sa-email" className="t-label">Email</label>
      <input id="sa-email" className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
      <label htmlFor="sa-password" className="t-label">Password</label>
      <input id="sa-password" className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      {SA_EMAIL && SA_PW && <p className="t-meta">Demo super admin pre-filled — one click to sign in.</p>}
      {error && <p className="prose" role="alert">{error}</p>}
      <div><button type="submit" className="btn btn-primary" disabled={busy || !email.trim() || !password}>Sign in as super admin</button></div>
    </form>
  );
}

/** A demo form: sign-up is by invitation during the pilot. It sends and stores nothing, and says so. */
function RequestAccess() {
  const [done, setDone] = useState(false);
  const [email, setEmail] = useState("");
  const [org, setOrg] = useState("");
  if (done) {
    return (
      <div className="landing-form">
        <p className="prose">Sign-up is by invitation during the pilot: the platform's super admin creates each organisation and its keys.</p>
        <p className="prose ink-2">Nothing was sent or stored: this is a demo form.</p>
      </div>
    );
  }
  return (
    <form className="landing-form" onSubmit={(e) => { e.preventDefault(); setDone(true); }}>
      <label htmlFor="ra-email" className="t-label">Work email</label>
      <input id="ra-email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      <label htmlFor="ra-org" className="t-label">Organisation</label>
      <input id="ra-org" className="input" value={org} onChange={(e) => setOrg(e.target.value)} />
      <div><button type="submit" className="btn btn-primary" disabled={!email.trim() || !org.trim()}>Request access</button></div>
    </form>
  );
}

/** The public home page for anyone without a key (spec 2026-10-09; owner request: a SaaS page, not AI slop). */
export function LandingPage({ tourNote = false, signinNote = false }: { tourNote?: boolean; signinNote?: boolean }) {
  const [open, setOpen] = useState<"signin" | "access" | null>(null);
  const side = useRef<HTMLDivElement>(null);
  return (
    <>
      <header className="topbar" style={{ left: 0 }}>
        <span className="landing-brand">QCertChain</span>
        <nav aria-label="Explainers" className="landing-nav">
          <Link to="/tour" className="link">How it works</Link>
          <Link to="/technical" className="link">Technical approach</Link>
          <Link to="/scalability" className="link">Scalability</Link>
        </nav>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <LanguageSwitcher />
          <Button size="sm" onClick={() => setOpen("access")}>Request access</Button>
          <Button size="sm" variant="primary" onClick={() => setOpen("signin")}>Sign in</Button>
          <HelpButton entryKey="signin" />
        </div>
      </header>
      <main className="main" style={{ marginLeft: 0 }}>
        <SavedViewBanner />
        <section className="hero-band" aria-labelledby="hero-title">
          <div className="hero-inner">
            <div className="hero-text">
              {signinNote && (
                <p className="hero-note" data-testid="signin-note">
                  That page shows an organisation's live data: open an organisation under Try the console to see it.
                </p>
              )}
              {tourNote && (
                <p className="hero-note" data-testid="tour-note">
                  The guided tour runs on live data: open an organisation under Try the console and the tour starts.
                </p>
              )}
              <HeroStats />
              <h1 id="hero-title" className="landing-title">{HERO.title}</h1>
              <p className="landing-lead">{HERO.lead}</p>
              <div style={{ display: "flex", gap: 16, marginTop: 24, flexWrap: "wrap", alignItems: "center" }}>
                <Button variant="primary" onClick={() => side.current?.querySelector("button")?.focus()}>Open a sample console</Button>
                <Link to="/technical" className="hero-link">Read the technical approach</Link>
                <Link to="/tour" className="hero-link">Take the guided tour</Link>
              </div>
              <HeroLookup />
            </div>
            <CertificateLog />
          </div>
          <div className="hero-inner">
            <ol className="lifeline" aria-label="The life of a phishing domain">
              {LIFELINE.map((s) => (
                <li key={s.step} className={s.ours ? "ours" : undefined}>
                  <p className="lifeline-step">{s.step}</p>
                  <p className={s.ours ? "lifeline-note ours-note" : "lifeline-note"}>{s.note}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>
        <div className="landing">
          <div className="landing-main">
            <WhereNotToUseAI />
            <HowWeScale />
            <Block id="offer" title="What your security team gets" contrast={CONTRASTS.offer}>
              <Items items={OFFER} icons={OFFER_ICONS} />
            </Block>
            <Block id="evidence" title="How we collect evidence" contrast={CONTRASTS.evidence}
                   intro="Every confirmed domain comes with a bundle anyone can check, in six steps."><Steps items={EVIDENCE} chain /></Block>
            <section className="landing-block" aria-label="Pipeline"><PipelineDiagram /><Contrast c={CONTRASTS.pipeline} /></section>
            <SystemDesign />
            <Block id="timing" title={TIMING.title} intro={TIMING.intro} contrast={CONTRASTS.timing}><Timing /></Block>
            <Block id="after" title="After a phishing domain is confirmed" contrast={CONTRASTS.after}><Steps items={AFTER} /></Block>
            <Block id="security" title="Security and isolation" contrast={CONTRASTS.security}>
              <Items items={SECURITY} icons={SECURITY_ICONS} />
            </Block>
            <Block id="roadmap" title="On the roadmap" intro="Not built yet. Listed so you can see where the product is going.">
              <Items items={ROADMAP} tag="Not built yet" />
            </Block>
          </div>
          <div ref={side}><TryTheConsole /></div>
        </div>
        <footer className="landing-footer">
          <div className="landing-footer-inner">
            <p className="landing-footer-brand">QCertChain</p>
            <p className="landing-footer-text">{POSITIONING}</p>
          </div>
        </footer>
      </main>
      <Drawer open={open === "signin"} title="Sign in" onClose={() => setOpen(null)}>
        <SampleLogins />
        <div style={{ borderTop: "1px solid var(--hairline-firm)", margin: "24px 0 16px" }} />
        <p className="t-label">Platform super admin</p>
        <SuperAdminSignIn />
      </Drawer>
      <Drawer open={open === "access"} title="Request access" onClose={() => setOpen(null)}><RequestAccess /></Drawer>
    </>
  );
}
