import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type CandidateItem, type CandidateCounts, type Page, type TriageReasons } from "../lib/api";
import { fmtNum, fmtTime, sentence } from "../lib/format";
import { POLL_MS, useLiveQuery } from "../lib/viewState";
import { domainSeverity, useStatus } from "../lib/status";
import { Table, type Column } from "../components/Table";
import { SegmentedControl } from "../components/SegmentedControl";
import { Dropdown } from "../components/Dropdown";
import { StatusIndicator } from "../components/StatusIndicator";
import { ScoreBreakdown, featureText } from "../components/ScoreBreakdown";
import { SkeletonRows, ViewStateView } from "../components/States";
import { PageHeader } from "../components/Page";
import { Button } from "../components/Button";
import { StreamRail } from "../layout/StreamRail";
import { useToast } from "../components/Toast";
import { speak, useT } from "../lib/i18n";

type Filter = "all" | "candidate" | "confirmed" | "dismissed";
const FILTERS: Filter[] = ["all", "candidate", "confirmed", "dismissed"];
/** Owner decision 2026-10-09: the queue opens on confirmed domains; the live candidates are one click away. */
const DEFAULT_FILTER: Filter = "confirmed";

export function sourceLabel(s: string): string {
  return s === "certstream" || s === "replay" ? "ct" : s;
}

const SHORT: Record<string, string> = {
  brand_token_exact: "brand", lookalike: "lookalike", homoglyph_hit: "homoglyph", tld_risk: "tld risk", keyword_count: "keywords",
  shape: "shape", skeleton_exact: "skeleton", allowlisted: "allowlisted", public_suffix: "public suffix",
  multi_brand_cert: "multi-brand cert",
};
export function signalNames(reasons: TriageReasons | null | undefined): string {
  const rs = (reasons?.reasons ?? []).filter((x) => Number(x.contribution) > 0).sort((a, b) => Number(b.contribution) - Number(a.contribution));
  return rs.map((x) => SHORT[x.feature] ?? x.feature.replace(/_/g, " ")).join(", ");
}

/** Contributing features. Uses the row's triage_reasons, or the domain detail once it is cached (score hover). */
function SignalsCell({ r }: { r: CandidateItem }) {
  const cached = useQuery({ queryKey: ["domain", r.id], queryFn: () => api.domain(r.id), enabled: false });
  const text = signalNames(r.triage_reasons ?? cached.data?.triage);
  if (text) return <span title={(r.triage_reasons ?? cached.data?.triage)?.reasons.map((x) => `${featureText(x.feature)} ${fmtNum(Number(x.contribution), 2)}`).join("; ")}>{text}</span>;
  return <span className="ink-3" title="Not in the list response; hover the score to load the breakdown">{"–"}</span>;
}

type T = (key: string, vars?: Record<string, string | number>) => string;

/** The name, plus what a re-check or the owner said: never colour on a candidate, only words (DESIGN §2). */
export function DomainCell({ r }: { r: Pick<CandidateItem, "name" | "drill" | "site_up"> }) {
  return (
    <span style={{ display: "flex", gap: 8, alignItems: "center", minWidth: 0, maxWidth: "100%" }}>
      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", minWidth: 0 }}>{r.name}</span>
      {r.drill && <span className="tag tag-drill" style={{ fontFamily: "var(--font-sans)", flexShrink: 0 }}
                        title="Your own drill site: verified by you, not by the crawler">Drill</span>}
      {r.site_up === false && <span className="tag tag-down" style={{ fontFamily: "var(--font-sans)", flexShrink: 0 }}>Offline</span>}
    </span>
  );
}

type Site = "any" | "up" | "down";
type MinScore = "any" | "0.5" | "0.65" | "0.8";

/** Search box + filters, kept in the URL (the header search links here with ?q=). Typing waits 300 ms. */
function QueueFilters({ q, site, min, onChange }: { q: string; site: Site; min: MinScore;
                                                 onChange: (k: "q" | "site" | "min", v: string) => void }) {
  const [text, setText] = useState(q);
  useEffect(() => setText(q), [q]);
  useEffect(() => {
    if (text === q) return;
    const t = setTimeout(() => onChange("q", text.trim()), 300);
    return () => clearTimeout(t);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps
  const any = q || site !== "any" || min !== "any";
  return (
    <div className="filters" role="search">
      <div className="field" style={{ flex: "1 1 240px" }}>
        <label htmlFor="queue-q" className="t-label">Search</label>
        <input id="queue-q" className="input" type="search" value={text} placeholder="Part of a domain name, e.g. aditya or sbi-"
               autoComplete="off" spellCheck={false} onChange={(e) => setText(e.target.value)} />
      </div>
      <div className="field">
        <Dropdown<Site> label="Site at last re-check" value={site} onChange={(v) => onChange("site", v)}
                        options={[{ value: "any", label: "Any" }, { value: "up", label: "Online" }, { value: "down", label: "Offline" }]} />
      </div>
      <div className="field">
        <Dropdown<MinScore> label="Name score" value={min} onChange={(v) => onChange("min", v)}
                            options={[{ value: "any", label: "Any" }, { value: "0.5", label: "0.50 and up" },
                                      { value: "0.65", label: "0.65 and up" }, { value: "0.8", label: "0.80 and up" }]} />
      </div>
      {any && <Button size="sm" variant="ghost" onClick={() => { setText(""); onChange("q", ""); onChange("site", "any"); onChange("min", "any"); }}>Clear filters</Button>}
    </div>
  );
}

function makeColumns(t: T): Column<CandidateItem>[] {
  return [
    { key: "time", header: t("col.time"), width: 88, mono: true, render: (r) => fmtTime(r.first_seen), title: (r) => r.first_seen },
    { key: "domain", header: t("col.domain"), mono: true, render: (r) => <DomainCell r={r} />,
      title: (r) => r.name + (r.drill ? " · drill site, owner verified" : "") + (r.site_up === false ? " · offline at the last re-check" : "") },
    { key: "brand", header: t("col.brand"), width: 112, render: (r) => r.brand_matched ?? <span className="ink-3">None</span>, title: (r) => r.brand_matched ?? "" },
    { key: "score", header: t("col.triageScore"), width: 96, align: "right", render: (r) => <ScoreBreakdown score={r.triage_score} reasons={r.triage_reasons} domainId={r.id} /> },
    { key: "signals", header: t("col.signals"), width: 152, render: (r) => <SignalsCell r={r} /> },
    { key: "source", header: t("col.source"), width: 64, mono: true, render: (r) => sourceLabel(r.source) },
    { key: "status", header: t("col.status"), width: 192, render: (r) => { const s = domainSeverity(r.status); return <StatusIndicator severity={s.severity} label={t("status." + r.status)} />; } },
  ];
}

/** Keyed row diffing: never reorder under the pointer or while a row is open; queue new rows behind a bar. */
export function useHeldRows(incoming: CandidateItem[] | undefined, hold: boolean, resetKey: string) {
  const [shown, setShown] = useState<CandidateItem[]>([]);
  const [pending, setPending] = useState<CandidateItem[] | null>(null);
  const [flash, setFlash] = useState<Set<number>>(() => new Set());
  const shownRef = useRef<CandidateItem[]>([]);
  const keyRef = useRef(resetKey);
  const timer = useRef<ReturnType<typeof setTimeout>>();

  const apply = useCallback((rows: CandidateItem[], animate: boolean) => {
    const prev = new Map(shownRef.current.map((r) => [r.id, r]));
    const changed = animate && prev.size ? rows.filter((r) => prev.get(r.id)?.status !== r.status).map((r) => r.id) : [];
    shownRef.current = rows;
    setShown(rows);
    setPending(null);
    if (changed.length) {
      setFlash(new Set(changed));
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setFlash(new Set()), 400);
    }
  }, []);

  useEffect(() => {
    if (!incoming) return;
    if (keyRef.current !== resetKey) {
      keyRef.current = resetKey;
      apply(incoming, false);
      return;
    }
    if (hold && shownRef.current.length) {
      const by = new Map(incoming.map((r) => [r.id, r]));
      const updated = shownRef.current.map((r) => by.get(r.id) ?? r);
      shownRef.current = updated;
      setShown(updated);
      const known = new Set(updated.map((r) => r.id));
      setPending(incoming.some((r) => !known.has(r.id)) ? incoming : null);
    } else {
      apply(incoming, true);
    }
  }, [incoming]); // eslint-disable-line react-hooks/exhaustive-deps

  const known = new Set(shown.map((r) => r.id));
  const newCount = pending ? pending.filter((r) => !known.has(r.id)).length : 0;
  return { shown, flash, newCount, applyPending: () => pending && apply(pending, true) };
}

export function LiveQueuePage() {
  const [params, setParams] = useSearchParams();
  const toast = useToast();
  const { t, lang } = useT();
  const [voice, setVoice] = useState(false);
  const raw = params.get("status");
  const filter: Filter = FILTERS.includes(raw as Filter) ? (raw as Filter) : DEFAULT_FILTER;
  // spec 2026-10-09 §5: an organisation sees its own sector first ("other": every sector)
  const { data: sys } = useStatus();
  const own = sys?.org.category && sys.org.category !== "other" ? sys.org.category : "all";
  // An organisation sees only its own sector; cross-sector browsing is a platform (super admin) concern, so the
  // sector picker is not shown here. The sector still comes from the URL if a link sets it, else the org's own.
  const sector = params.get("sector") ?? own;
  // An org with its own brand (demo_brand) sees only its brand's candidates by default — not the whole CT firehose.
  const brand = params.get("brand") ?? sys?.org.brand ?? undefined;
  const domainId = params.get("domain");
  const search = params.get("q") ?? "";
  const site = (["up", "down"].includes(params.get("site") ?? "") ? params.get("site") : "any") as Site;
  const min = (["0.5", "0.65", "0.8"].includes(params.get("min") ?? "") ? params.get("min") : "any") as MinScore;
  const extraQ = { q: search || undefined, site: site === "any" ? undefined : site, min_score: min === "any" ? undefined : Number(min) } as const;
  const viewKey = `${filter}|${search}|${site}|${min}`;
  const setParam = (k: "q" | "site" | "min", v: string) => setParams((p) => {
    const next = new URLSearchParams(p);
    if (!v || v === "any") next.delete(k); else next.set(k, v);
    return next;
  }, { replace: true });
  const [pointerIn, setPointerIn] = useState(false);
  const [older, setOlder] = useState<{ rows: CandidateItem[]; cursor: string | null; filter: string } | null>(null);

  const q = useLiveQuery<Page<CandidateItem>>({
    queryKey: ["candidates", filter, sector, brand ?? "", search, site, min],
    queryFn: (s) => api.candidates({ status: filter === "all" ? undefined : filter, sector: sector === "all" ? undefined : sector, brand, limit: 200, ...extraQ }, s),
    poll: POLL_MS,
    keepPrevious: true,
  });
  // Counts change slowly; polled at a third of the rate to stay well inside the request budget.
  const counts = useLiveQuery<CandidateCounts>({ queryKey: ["candidate-counts", brand ?? "", search], queryFn: (s) => api.candidateCounts(brand, s, search), poll: 15000, isEmpty: () => false });

  const incoming = q.query.isPlaceholderData ? undefined : q.data?.items;
  const held = useHeldRows(incoming, pointerIn || domainId !== null, viewKey);
  const extra = older && older.filter === viewKey ? older.rows : [];
  const ids = new Set(held.shown.map((r) => r.id));
  const rows = [...held.shown, ...extra.filter((r) => !ids.has(r.id))];
  const nextCursor = older && older.filter === viewKey ? older.cursor : q.data?.next_cursor ?? null;

  // Confirmed view: group by campaign so one operator's linked domains sit together. Rows sharing a # are the
  // same campaign (shared hosting, nameservers, kit); the # opens that campaign's graph.
  const confirmedView = filter === "confirmed";
  const display = useMemo(() => {
    if (!confirmedView) return rows;
    return [...rows].sort((a, b) => {
      const ca = a.campaign_id ?? "~", cb = b.campaign_id ?? "~";  // null campaign sorts last
      return ca < cb ? -1 : ca > cb ? 1 : new Date(b.first_seen).getTime() - new Date(a.first_seen).getTime();
    });
  }, [rows, confirmedView]);
  const campLabel = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of display) if (r.campaign_id && !m.has(r.campaign_id)) m.set(r.campaign_id, m.size + 1);
    return m;
  }, [display]);
  const campaignCount = campLabel.size;
  const base = useMemo(() => makeColumns(t), [t]);
  const columns = useMemo<Column<CandidateItem>[]>(() => {
    if (!confirmedView) return base;
    const campaign: Column<CandidateItem> = {
      key: "campaign", header: t("col.campaign"), width: 104,
      render: (r) => r.campaign_id
        ? <Link to={`/campaigns/${encodeURIComponent(r.campaign_id)}`} className="link mono" onClick={(e) => e.stopPropagation()}>#{campLabel.get(r.campaign_id)}</Link>
        : <span className="ink-3">–</span>,
      title: (r) => (r.campaign_id ? `Campaign #${campLabel.get(r.campaign_id)} — open its graph` : "not yet in a campaign"),
    };
    return [base[0], base[1], campaign, ...base.slice(2)];  // after Time, Domain
  }, [confirmedView, campLabel, base, t]);

  const loadOlder = async () => {
    if (!nextCursor) return;
    try {
      const p = await api.candidates({ status: filter === "all" ? undefined : filter, sector: sector === "all" ? undefined : sector, brand, limit: 200, cursor: nextCursor, ...extraQ });
      setOlder({ rows: [...extra, ...p.items], cursor: p.next_cursor, filter: viewKey });
    } catch {
      toast("Could not load older rows. The API did not answer; try again in a moment.");
    }
  };

  const setFilter = (f: Filter) => {
    const next = new URLSearchParams(params);
    if (f === DEFAULT_FILTER) next.delete("status"); else next.set("status", f);
    setParams(next, { replace: true });
  };
  const open = (id: number) => {
    const next = new URLSearchParams(params);
    next.set("domain", String(id));
    setParams(next);
  };
  const c = counts.data;

  // Voice cue (R5): announce aloud when the confirmed count rises, in the chosen language. The toggle is the user
  // gesture browsers require before speech; off by default so nothing speaks unprompted.
  const prevConfirmed = useRef<number | null>(null);
  useEffect(() => {
    const n = counts.data?.confirmed;
    if (n == null) return;
    if (voice && prevConfirmed.current != null && n > prevConfirmed.current) speak(t("alert.confirmed"), lang);
    prevConfirmed.current = n;
  }, [counts.data?.confirmed, voice, lang, t]);

  return (
    <div>
      <PageHeader
        title={t("queue.title")}
        meta={t("queue.meta")}
        actions={<div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <Button size="sm" aria-pressed={voice} onClick={() => { setVoice((v) => !v); if (!voice) speak(t("alert.confirmed"), lang); }}
                  title="Read new confirmed-domain alerts aloud in the chosen language">
            {voice ? t("voice.on") : t("voice.off")}
          </Button>
          <div data-tour="status-filter">
          <SegmentedControl<Filter>
            label={t("queue.filterLabel")}
            value={filter}
            onChange={setFilter}
            segments={[
              { value: "all", label: t("queue.filter.all"), count: c ? c.all : null },
              { value: "candidate", label: t("queue.filter.candidate"), count: c ? c.candidate : null },
              { value: "confirmed", label: t("queue.filter.confirmed"), count: c ? c.confirmed : null },
              { value: "dismissed", label: t("queue.filter.dismissed"), count: c ? c.dismissed : null },
            ]}
          /></div>
        </div>}
      />
      <QueueFilters q={search} site={site} min={min} onChange={setParam} />
      {held.newCount > 0 && (
        <button type="button" className="btn btn-ghost" onClick={held.applyPending}
                style={{ width: "100%", justifyContent: "flex-start", background: "var(--action-weak)", marginBottom: 8 }}>
          {t("queue.newApply", { n: held.newCount })}
        </button>
      )}
      <ViewStateView
        state={q.state}
        what="the live queue"
        onRetry={() => q.query.refetch()}
        skeleton={<SkeletonRows columns={columns.map((x) => x.width)} rows={25} density="compact" />}
        empty={search || site !== "any" || min !== "any"
          ? "No domains match these filters. Clear the search or a filter to see more."
          : filter === "all"
          ? "No domains yet. Candidates appear here as the certificate stream is triaged; if the stream is down, System health says why."
          : `No ${sentence(filter).toLowerCase()} domains yet.`}
      >
        {() => (
          <>
            {filter === "candidate" && rows.length > 0 && (
              <p className="t-meta" style={{ marginBottom: 8 }}>{t("queue.candidateNote")}</p>
            )}
            {filter === "dismissed" && rows.length > 0 && (
              <p className="t-meta" style={{ marginBottom: 8 }}>{t("queue.dismissedNote")}</p>
            )}
            {confirmedView && rows.length > 0 && (
              <p className="t-meta" style={{ marginBottom: 8 }}>
                {campaignCount === 1 ? t("queue.oneCampaign") : t("queue.nCampaigns", { n: campaignCount })}
              </p>
            )}
            <div data-tour="queue"><Table<CandidateItem>
              label="Live queue"
              columns={columns}
              rows={display}
              rowKey={(r) => r.id}
              density="compact"
              selectedKey={domainId ? Number(domainId) : null}
              rowBar={(r) => domainSeverity(r.status).severity}
              flashKeys={held.flash}
              virtualizeAbove={200}
              maxHeight={rows.length > 200 ? "calc(100vh - 220px)" : undefined}
              onOpen={(r) => open(r.id)}
              onPointerInside={setPointerIn}
            /></div>
            <div style={{ display: "flex", gap: 12, alignItems: "center", marginTop: 8 }}>
              <span className="t-meta">{t("queue.rows", { n: rows.length })}</span>
              {nextCursor && <Button size="sm" onClick={loadOlder}>{t("queue.loadOlder")}</Button>}
            </div>
          </>
        )}
      </ViewStateView>
      <StreamRail onOpen={open} brands={counts.data?.brands} />
    </div>
  );
}
