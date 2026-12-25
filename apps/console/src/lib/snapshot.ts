// Saved view (owner decision 2026-12-26): when the live system (the laptop behind the tunnel) does not answer, the
// site serves the last real responses recorded by scripts/snapshot_site.py, for the read-only logins it holds, and
// says so in a banner. Nothing here is invented: every body is a response the API really sent at `taken_at`.
import { useSyncExternalStore } from "react";

export type SavedResponse = { s: number; t: string; b: string; b64?: true };
export type Snapshot = { taken_at: string; org: string | null; responses: Record<string, SavedResponse> };

const RETRY_LIVE_MS = 60_000; // in the saved view, try the live system again once a minute
let activeUntil = 0;
let takenAt: string | null = null;
const listeners = new Set<() => void>();
const files = new Map<string, Promise<Snapshot | null>>();

export const savedViewActive = (): boolean => Date.now() < activeUntil;

function enter(at: string): void {
  activeUntil = Date.now() + RETRY_LIVE_MS;
  if (takenAt !== at) { takenAt = at; listeners.forEach((l) => l()); }
}

/** The live system answered: leave the saved view. */
export function leaveSavedView(): void {
  activeUntil = 0;
  if (takenAt !== null) { takenAt = null; listeners.forEach((l) => l()); }
}

export function useSavedView(): string | null {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => takenAt);
}

/** File name for a key: a hash prefix, so the published files never carry a key. */
export async function keyFile(key: string | null): Promise<string> {
  if (!key) return "public";
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  return Array.from(new Uint8Array(d).slice(0, 8), (x) => x.toString(16).padStart(2, "0")).join("");
}

function load(name: string): Promise<Snapshot | null> {
  let p = files.get(name);
  if (!p) {
    p = fetch(`/snapshot/${name}.json`)
      .then(async (r) => {
        const s = r.ok ? (await r.json()) as Snapshot : null;
        return s && typeof s.taken_at === "string" && s.responses && typeof s.responses === "object" ? s : null;
      })
      .catch(() => null);
    files.set(name, p);
  }
  return p;
}

/** The saved response for `path`: exact first, then the same path without its query. */
export function find(snap: Snapshot, path: string): SavedResponse | null {
  return snap.responses[path] ?? snap.responses[path.split("?")[0]] ?? null;
}

function toResponse(e: SavedResponse): Response {
  const body = e.b64 ? Uint8Array.from(atob(e.b), (c) => c.charCodeAt(0)) : e.b;
  return new Response(body, { status: e.s, headers: { "content-type": e.t } });
}

function problem(status: number, detail: string): Response {
  return new Response(JSON.stringify({ type: "about:blank", title: "Saved view", status, detail }),
                      { status, headers: { "content-type": "application/problem+json" } });
}

/** The saved answer for this request, or null when this login has no saved view (the caller then fails as usual). */
export async function savedResponse(path: string, method: string, key: string | null): Promise<Response | null> {
  const own = await load(await keyFile(key));
  const pub = key ? await load("public") : own;
  const snap = own ?? pub;
  if (!snap) return null;
  enter(snap.taken_at);
  if (method !== "GET" && method !== "HEAD") return problem(503, "This needs the live system; this is a saved view.");
  const hit = (own && find(own, path)) || (pub && find(pub, path));
  return hit ? toResponse(hit) : problem(503, "Not part of the saved view.");
}
