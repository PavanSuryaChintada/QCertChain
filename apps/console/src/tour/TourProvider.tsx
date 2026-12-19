import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { QUICK_STEPS, STEPS, resolveCtx, type TourCtx, type TourReads, type TourStep } from "./steps";

const STORAGE = "qcertchain.tour";

export interface TourState { active: boolean; index: number; ctx: TourCtx; full?: boolean }
const stepsOf = (s: TourState) => (s.full ? STEPS : QUICK_STEPS);
const IDLE: TourState = { active: false, index: 0, ctx: {} };

// Per tab: a reload (or signing in) resumes the tour where it was. Blocked storage means memory only.
function load(): TourState {
  try {
    const raw = window.sessionStorage.getItem(STORAGE);
    const s = raw ? { ...IDLE, ...(JSON.parse(raw) as Partial<TourState>) } : IDLE;
    // a position saved by an older version of the tour may no longer exist: start idle rather than break the page
    if (Number.isInteger(s.index) && s.index >= 0 && s.index < stepsOf(s).length) return s;
  } catch {
    /* blocked or corrupt: start idle */
  }
  return IDLE;
}

function save(s: TourState): void {
  try {
    if (s.active) window.sessionStorage.setItem(STORAGE, JSON.stringify(s));
    else window.sessionStorage.removeItem(STORAGE);
  } catch {
    /* blocked: memory only */
  }
}

export interface Tour {
  state: TourState;
  steps: TourStep[];
  starting: boolean;
  /** `replace`: the first step replaces the current entry (from /tour, so browser Back does not restart the tour) */
  start: (opts?: { replace?: boolean; full?: boolean }) => Promise<void>;
  next: () => void;
  back: () => void;
  exit: () => void;
}

const TourContext = createContext<Tour | null>(null);

/** Sits above the sign-in gate so the tour survives signing in. Navigation happens in the actions, never in effects. */
export function TourProvider({ children, reads = api }: { children: ReactNode; reads?: TourReads }) {
  const nav = useNavigate();
  const [state, setState] = useState<TourState>(load);
  const [starting, setStarting] = useState(false);
  // Refs keep every action's identity stable across navigation (useNavigate's function changes with the location).
  const cur = useRef(state);
  cur.current = state;
  const navRef = useRef(nav);
  navRef.current = nav;
  const readsRef = useRef(reads);
  readsRef.current = reads;
  const busy = useRef(false);

  const go = useCallback((s: TourState, replace = false) => {
    setState(s);
    save(s);
    if (s.active) navRef.current(stepsOf(s)[s.index].route(s.ctx), { replace });
  }, []);

  const start = useCallback(async (opts?: { replace?: boolean; full?: boolean }) => {
    if (busy.current) return; // StrictMode runs effects twice; one tour at a time
    busy.current = true;
    setStarting(true);
    try {
      go({ active: true, index: 0, ctx: await resolveCtx(readsRef.current), full: opts?.full }, opts?.replace ?? false);
    } finally {
      busy.current = false;
      setStarting(false);
    }
  }, [go]);

  const exit = useCallback(() => go(IDLE), [go]);
  const next = useCallback(() => {
    const s = cur.current;
    if (!s.active) return;
    if (s.index >= stepsOf(s).length - 1) exit();
    else go({ ...s, index: s.index + 1 });
  }, [go, exit]);
  const back = useCallback(() => {
    const s = cur.current;
    if (s.active && s.index > 0) go({ ...s, index: s.index - 1 });
  }, [go]);

  const value = useMemo<Tour>(() => ({ state, steps: stepsOf(state), starting, start, next, back, exit }),
    [state, starting, start, next, back, exit]);
  return <TourContext.Provider value={value}>{children}</TourContext.Provider>;
}

export function useTour(): Tour {
  const t = useContext(TourContext);
  if (!t) throw new Error("useTour must be used inside TourProvider");
  return t;
}
