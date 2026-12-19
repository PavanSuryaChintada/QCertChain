import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { PageHeader } from "../components/Page";
import { useTour } from "./TourProvider";

/** /tour: starts the guided tour on this organisation's data, then the tour navigates to its first step. */
export function TourStartPage() {
  const { start } = useTour();
  const full = useSearchParams()[0].get("full") === "1";
  useEffect(() => { void start({ replace: true, full }); }, [start, full]); // Back from the first step leaves, not restarts
  return <PageHeader title="How it works" meta="Preparing the tour from your organisation's data." />;
}
