import { fmtDateTime } from "../lib/format";
import { useSavedView } from "../lib/snapshot";

/** Says plainly that the page is a saved view, and when it was last updated (CLAUDE.md §2.5: label the mode). */
export function SavedViewBanner() {
  const at = useSavedView();
  if (!at) return null;
  return (
    <div className="saved-bar" role="status" data-testid="saved-view">
      <strong>Saved view</strong>
      <span>The live system is offline. Showing what it recorded, last updated {fmtDateTime(at)}.</span>
    </div>
  );
}
