import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, toApiError, type MonitorAlert, type MonitorCounts, type MonitorStatus, type Page } from "../lib/api";
import { fmtDateTime } from "../lib/format";
import { useStatus } from "../lib/status";
import { POLL_MS, useLiveQuery } from "../lib/viewState";
import { Table, type Column } from "../components/Table";
import { Button } from "../components/Button";
import { SegmentedControl } from "../components/SegmentedControl";
import { SkeletonRows, ViewStateView, errorCopy } from "../components/States";
import { PageHeader } from "../components/Page";
import { useToast } from "../components/Toast";

const KIND_TEXT: Record<MonitorAlert["kind"], string> = {
  new_login_form: "New login form",
  form_action_foreign: "Form posts to another site",
  new_cert_name: "New certificate name",
};

/** What changed, in one line, from the alert's detail. */
function change(a: MonitorAlert): string {
  const d = a.detail ?? {};
  if (a.kind === "new_login_form") return `password forms ${String(d.password_forms_before ?? "?")} → ${String(d.password_forms_now ?? "?")}`;
  if (a.kind === "form_action_foreign")
    return `posts to ${String(d.form_posts_to ?? "?")}${d.has_password ? ", asks for a password" : ""}${d.first_observation ? " (seen on the first check)" : ""}`;
  return `certificate issued for ${String(d.name ?? a.url)}`;
}

export function SiteMonitorPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [status, setStatus] = useState<MonitorStatus>("needs_review");
  const st = useStatus();
  const readOnly = st.data?.key_kind === "demo";
  const counts = useLiveQuery<MonitorCounts>({ queryKey: ["monitor-counts"], queryFn: (s) => api.monitorCounts(s), poll: POLL_MS, isEmpty: () => false });
  const q = useLiveQuery<Page<MonitorAlert>>({ queryKey: ["monitor", status], queryFn: (s) => api.monitorAlerts({ status, limit: 100 }, s), poll: POLL_MS, keepPrevious: true });
  const review = useMutation({
    mutationFn: ({ id, to }: { id: number; to: "dismissed" | "escalated" }) => api.reviewAlert(id, to),
    onSuccess: (a) => {
      toast(a.status === "escalated" ? "Escalated. Tell the company about this page; nothing was sent." : "Dismissed.");
      void qc.invalidateQueries({ queryKey: ["monitor"] });
      void qc.invalidateQueries({ queryKey: ["monitor-counts"] });
    },
    onError: (err) => toast(errorCopy(toApiError(err), "the review")),
  });
  const why = readOnly ? "The demo key is read-only." : undefined;

  const columns: Column<MonitorAlert>[] = [
    { key: "at", header: "Seen", width: 168, mono: true, render: (a) => fmtDateTime(a.created_at) },
    { key: "brand", header: "Company", width: 160, render: (a) => a.brand ?? "–" },
    { key: "kind", header: "Change", width: 200, render: (a) => KIND_TEXT[a.kind] ?? a.kind },
    { key: "url", header: "Page", mono: true, render: (a) => <span style={{ overflowWrap: "anywhere" }}>{a.url}</span>, title: (a) => a.url },
    { key: "what", header: "Detail", render: (a) => change(a), title: (a) => JSON.stringify(a.detail ?? {}) },
    ...(status === "needs_review" ? [{
      key: "act", header: "Review", width: 184,
      render: (a: MonitorAlert) => (
        <span style={{ display: "flex", gap: 8 }}>
          <Button size="sm" disabled={readOnly || review.isPending} disabledReason={why}
                  onClick={() => review.mutate({ id: a.id, to: "escalated" })}>Escalate</Button>
          <Button size="sm" variant="ghost" disabled={readOnly || review.isPending} disabledReason={why}
                  onClick={() => review.mutate({ id: a.id, to: "dismissed" })}>Dismiss</Button>
        </span>
      ),
    }] : []),
  ];

  const c = counts.query.data;
  return (
    <div>
      <PageHeader title="Site monitor"
                  meta="Changes on the protected companies' own pages, for a person to review. A hacked page keeps the company's real certificate, so certificate monitoring cannot see it. An alert is never a verdict; it names one page, never the whole domain, and nothing is sent." />
      <div style={{ marginBottom: 16 }}>
        <SegmentedControl<MonitorStatus> label="Review status" value={status} onChange={setStatus} segments={[
          { value: "needs_review", label: "Needs review", count: c?.needs_review ?? null },
          { value: "escalated", label: "Escalated", count: c?.escalated ?? null },
          { value: "dismissed", label: "Dismissed", count: c?.dismissed ?? null },
        ]} />
      </div>
      <ViewStateView state={q.state} what="the site monitor" onRetry={() => q.query.refetch()}
                     empty={status === "needs_review" ? "Nothing to review. The monitor re-checks every protected page on a schedule." : "None yet."}
                     skeleton={<SkeletonRows columns={columns.map((x) => x.width)} rows={8} />}>
        {(p) => <Table<MonitorAlert> label="Site monitor alerts" columns={columns} rows={p.items} rowKey={(a) => a.id} />}
      </ViewStateView>
    </div>
  );
}
