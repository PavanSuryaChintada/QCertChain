import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { AlertItem } from "../lib/api";
import { api } from "../lib/api";
import { fmtTime } from "../lib/format";
import { useStatus } from "../lib/status";
import { useLiveQuery } from "../lib/viewState";
import { useToast } from "../components/Toast";
import { Button } from "../components/Button";

const POLL = 20000;
const read = (k: string): string | null => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private mode: in-memory only */ } };

/** Where an alert leads: the domain drawer on the queue, the complaint tracker, or the site monitor. */
function href(a: AlertItem): string {
  if (a.kind === "complaint") return "/complaints";
  if (a.kind === "page_changed") return "/monitor";
  return a.domain_id ? `/queue?status=all&domain=${a.domain_id}` : "/queue";
}

function popup(a: AlertItem) {
  if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
  try { new Notification(`QCertChain: ${a.name}`, { body: a.text, tag: `${a.kind}:${a.name}:${a.at}` }); } catch { /* unsupported */ }
}

/** In-app alerts for the signed-in organisation: a counter in the header, a list, a toast for each new one and, if the
 *  analyst allows it, a browser pop-up while the console is open. Nothing is emailed (CLAUDE.md: the repo sends no email). */
export function AlertsBell() {
  const { data: sys } = useStatus();
  const org = sys?.org.slug ?? "";
  const seenKey = `qcc.alerts.seen.${org}`;
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState<string | null>(() => read(seenKey));
  const [perm, setPerm] = useState(typeof Notification === "undefined" ? "unsupported" : Notification.permission);
  const newest = useRef<string | null>(null);
  const wrap = useRef<HTMLDivElement>(null);
  useEffect(() => setSeen(read(seenKey)), [seenKey]);

  const q = useLiveQuery<AlertItem[]>({ queryKey: ["alerts", org], queryFn: (s) => api.alerts(null, s), poll: POLL,
                                        enabled: !!org, isEmpty: () => false });
  const items = q.data ?? [];
  const unread = items.filter((a) => !seen || a.at > seen).length;

  // A toast (and pop-up) for alerts that arrive while the console is open; the first load only fills the list.
  useEffect(() => {
    if (!q.data) return;
    const top = q.data[0]?.at ?? "";
    if (newest.current !== null) {
      const fresh = q.data.filter((a) => a.at > (newest.current as string)).slice(0, 3);
      for (const a of fresh.reverse()) { toast(`${a.text}: ${a.name}`); popup(a); }
    }
    newest.current = newest.current === null || top > newest.current ? top : newest.current;
  }, [q.data, toast]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open]);

  const markRead = () => {
    const at = items[0]?.at ?? new Date().toISOString();
    write(seenKey, at);
    setSeen(at);
  };
  const allowPopups = async () => {
    if (typeof Notification === "undefined") return;
    setPerm(await Notification.requestPermission());
  };

  return (
    <div ref={wrap} style={{ position: "relative" }}>
      <Button size="sm" variant={unread ? "primary" : "secondary"} aria-expanded={open} aria-haspopup="dialog"
              onClick={() => setOpen((o) => !o)} title="Alerts for your organisation">
        Alerts{unread ? <span className="mono" style={{ marginLeft: 8 }}>{unread > 49 ? "50+" : unread}</span> : null}
      </Button>
      {open && (
        <div role="dialog" aria-label="Alerts" className="overlay alerts-panel">
          <div className="alerts-head">
            <p className="t-section">Alerts</p>
            {unread > 0 && <Button size="sm" variant="ghost" onClick={markRead}>Mark all read</Button>}
          </div>
          {items.length === 0 ? (
            <p className="t-meta" style={{ padding: 16 }}>Nothing in the last 24 hours. New confirmations, sites going offline,
              new look-alikes of your brand and complaint updates appear here.</p>
          ) : (
            <ul className="alerts-list">
              {items.map((a) => (
                <li key={`${a.kind}:${a.name}:${a.at}`} className={!seen || a.at > seen ? "unread" : undefined}>
                  <Link to={href(a)} className="alerts-item" onClick={() => setOpen(false)}>
                    <span className="t-meta mono">{fmtTime(a.at)}</span>
                    <span>{a.text}</span>
                    <span className="mono ink-2" style={{ overflowWrap: "anywhere" }}>{a.name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <div className="alerts-foot t-meta">
            {perm === "granted" ? "Browser pop-ups are on while the console is open."
              : perm === "denied" ? "Browser pop-ups are blocked in this browser's site settings."
              : perm === "unsupported" ? "This browser has no pop-up notifications."
              : <Button size="sm" onClick={allowPopups}>Turn on browser pop-ups</Button>}
          </div>
        </div>
      )}
    </div>
  );
}
