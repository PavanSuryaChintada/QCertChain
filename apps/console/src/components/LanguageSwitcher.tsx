import { LANGS, useT } from "../lib/i18n";
import { SegmentedControl } from "./SegmentedControl";

/** EN / తెలుగు / हिन्दी. One control, on every screen via the header (and the signed-out landing). */
export function LanguageSwitcher() {
  const { lang, setLang, t } = useT();
  return (
    <SegmentedControl
      label={t("lang.label")}
      segments={LANGS.map((l) => ({ value: l.code, label: l.label }))}
      value={lang}
      onChange={setLang}
    />
  );
}
