/**
 * Home-rolled i18n (R5). No dependency — the console's visible strings are a bounded set, so a dictionary plus a
 * context is lighter than react-i18next for three static languages. `t(key)` falls back English → key, so a screen
 * that has not been translated yet shows English rather than a blank. Web Speech reads an alert aloud (te-IN/hi-IN).
 */
import { watchTranslation } from "./domTranslate";
import { HI, TE } from "./strings";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Lang = "en" | "te" | "hi";
export const LANGS: { code: Lang; label: string }[] = [
  { code: "en", label: "English" }, { code: "te", label: "తెలుగు" }, { code: "hi", label: "हिन्दी" },
];
const BCP47: Record<Lang, string> = { en: "en-IN", te: "te-IN", hi: "hi-IN" };
const STORE_KEY = "qcc_lang";

/** Translations for the main flow. en is the source of truth; te/hi cover the demo path. Add keys as screens are
 *  translated — a missing key falls back to English, never to a blank. */
const DICT: Record<Lang, Record<string, string>> = {
  en: {
    "nav.dashboard": "Dashboard",
    "nav.overview": "Architecture", "nav.queue": "Live queue", "nav.campaigns": "Campaigns", "nav.evidence": "Evidence",
    "nav.email": "Email analyzer", "nav.ledger": "Ledger", "nav.metrics": "Metrics", "nav.ops": "Ops log", "nav.monitor": "Site monitor", "nav.complaints": "Complaints", "nav.groupWork": "Work", "nav.groupAbout": "About the system",
    "nav.technical": "Technical approach", "nav.scalability": "Scalability", "nav.tour": "How it works", "nav.health": "System health",
    "lang.label": "Language",
    "queue.title": "Live queue",
    "queue.meta": "Nominated by triage from CT and email links. Refreshes every 5s.",
    "queue.filterLabel": "Filter by status",
    "queue.filter.all": "All", "queue.filter.candidate": "Candidates", "queue.filter.confirmed": "Confirmed",
    "queue.filter.dismissed": "Dismissed",
    "queue.rows": "{n} rows", "queue.loadOlder": "Load older", "queue.newApply": "{n} new — click to apply",
    "queue.candidateNote": "Flagged by triage on the name alone — suspicious, not accused. Each one waits for its page to be fetched and checked for real evidence.",
    "queue.dismissedNote": "Checked and cleared: the name looked suspicious, but the fetched page showed no evidence of phishing. Nothing here is accused.",
    "queue.oneCampaign": "All confirmed domains here belong to one campaign — the same operator's linked infrastructure. Open # to see the graph.",
    "queue.nCampaigns": "Grouped into {n} campaigns. Rows sharing a # are one operator's linked infrastructure; open # to see the graph.",
    "col.time": "Time", "col.domain": "Domain", "col.campaign": "Campaign", "col.score": "Score",
    "col.brand": "Brand matched", "col.triageScore": "Triage score", "col.signals": "Signals", "col.source": "Source",
    "col.status": "Status",
    "status.candidate": "Candidate", "status.confirmed": "Confirmed", "status.dismissed": "Dismissed",
    "status.unreachable": "Unreachable",
    "voice.on": "Voice alerts on", "voice.off": "Voice alerts off",
    "alert.confirmed": "Alert. A phishing domain has been confirmed.",
    "landing.signin": "Sign in", "landing.readonly": "Read-only", "landing.try": "Try the console",
  },
  te: {
    "nav.dashboard": "డాష్‌బోర్డ్",
    "nav.overview": "నిర్మాణం", "nav.queue": "ప్రత్యక్ష క్యూ", "nav.campaigns": "ప్రచారాలు", "nav.evidence": "సాక్ష్యం",
    "nav.email": "ఇమెయిల్ విశ్లేషణ", "nav.ledger": "లెడ్జర్", "nav.metrics": "కొలమానాలు", "nav.ops": "కార్యకలాపాల లాగ్", "nav.monitor": "సైట్ పర్యవేక్షణ", "nav.complaints": "ఫిర్యాదులు", "nav.groupWork": "పని", "nav.groupAbout": "వ్యవస్థ గురించి",
    "nav.technical": "సాంకేతిక విధానం", "nav.scalability": "స్కేలబిలిటీ", "nav.tour": "ఇది ఎలా పనిచేస్తుంది", "nav.health": "సిస్టమ్ స్థితి",
    "lang.label": "భాష",
    "queue.title": "ప్రత్యక్ష క్యూ",
    "queue.meta": "CT మరియు ఇమెయిల్ లింకుల నుండి ట్రయాజ్ ద్వారా ఎంపిక చేయబడినవి. ప్రతి 5 సెకన్లకు రిఫ్రెష్ అవుతుంది.",
    "queue.filterLabel": "స్థితి ఆధారంగా వడపోత",
    "queue.filter.all": "అన్నీ", "queue.filter.candidate": "అనుమానితాలు", "queue.filter.confirmed": "ధృవీకరించబడినవి",
    "queue.filter.dismissed": "తోసిపుచ్చబడినవి",
    "queue.rows": "{n} వరుసలు", "queue.loadOlder": "పాతవి చూడండి", "queue.newApply": "{n} కొత్తవి — వర్తింపజేయడానికి క్లిక్ చేయండి",
    "queue.candidateNote": "కేవలం పేరు ఆధారంగా ట్రయాజ్ గుర్తించింది — అనుమానితం, నిందించలేదు. ప్రతిదాని పేజీని తెచ్చి నిజమైన ఆధారాల కోసం తనిఖీ చేసే వరకు వేచి ఉంటుంది.",
    "queue.dismissedNote": "తనిఖీ చేసి వదిలివేయబడింది: పేరు అనుమానాస్పదంగా ఉంది, కానీ తెచ్చిన పేజీలో ఫిషింగ్ ఆధారాలు కనిపించలేదు. ఇక్కడ దేనినీ నిందించలేదు.",
    "queue.oneCampaign": "ఇక్కడి ధృవీకరించబడిన డొమైన్లన్నీ ఒకే ప్రచారానికి చెందినవి — ఒకే ఆపరేటర్ యొక్క అనుసంధానిత మౌలిక సదుపాయం. గ్రాఫ్ చూడటానికి # తెరవండి.",
    "queue.nCampaigns": "{n} ప్రచారాలుగా విభజించబడింది. ఒకే # ఉన్న వరుసలు ఒకే ఆపరేటర్ మౌలిక సదుపాయం; గ్రాఫ్ చూడటానికి # తెరవండి.",
    "col.time": "సమయం", "col.domain": "డొమైన్", "col.campaign": "ప్రచారం", "col.score": "స్కోరు",
    "col.brand": "సరిపోలిన బ్రాండ్", "col.triageScore": "ట్రయాజ్ స్కోరు", "col.signals": "సంకేతాలు", "col.source": "మూలం",
    "col.status": "స్థితి",
    "status.candidate": "అనుమానితం", "status.confirmed": "ధృవీకరించబడింది", "status.dismissed": "తోసిపుచ్చబడింది",
    "status.unreachable": "చేరలేనిది",
    "voice.on": "వాయిస్ హెచ్చరికలు ఆన్", "voice.off": "వాయిస్ హెచ్చరికలు ఆఫ్",
    "alert.confirmed": "హెచ్చరిక. ఒక ఫిషింగ్ డొమైన్ ధృవీకరించబడింది.",
    "landing.signin": "సైన్ ఇన్", "landing.readonly": "చదవడానికి మాత్రమే", "landing.try": "కన్సోల్‌ను ప్రయత్నించండి",
  },
  hi: {
    "nav.dashboard": "डैशबोर्ड",
    "nav.overview": "संरचना", "nav.queue": "लाइव क्यू", "nav.campaigns": "अभियान", "nav.evidence": "साक्ष्य",
    "nav.email": "ईमेल विश्लेषक", "nav.ledger": "बहीखाता", "nav.metrics": "मेट्रिक्स", "nav.ops": "ऑप्स लॉग", "nav.monitor": "साइट निगरानी", "nav.complaints": "शिकायतें", "nav.groupWork": "काम", "nav.groupAbout": "सिस्टम के बारे में",
    "nav.technical": "तकनीकी दृष्टिकोण", "nav.scalability": "स्केलेबिलिटी", "nav.tour": "यह कैसे काम करता है", "nav.health": "सिस्टम स्थिति",
    "lang.label": "भाषा",
    "queue.title": "लाइव क्यू",
    "queue.meta": "CT और ईमेल लिंक से ट्राइएज द्वारा चुने गए। हर 5 सेकंड में रिफ़्रेश होता है।",
    "queue.filterLabel": "स्थिति के अनुसार छाँटें",
    "queue.filter.all": "सभी", "queue.filter.candidate": "संदिग्ध", "queue.filter.confirmed": "पुष्ट",
    "queue.filter.dismissed": "खारिज",
    "queue.rows": "{n} पंक्तियाँ", "queue.loadOlder": "पुराने देखें", "queue.newApply": "{n} नए — लागू करने के लिए क्लिक करें",
    "queue.candidateNote": "सिर्फ़ नाम के आधार पर ट्राइएज ने चिह्नित किया — संदिग्ध, आरोपित नहीं। हर एक अपने पेज के लाए जाने और असली सबूत की जाँच का इंतज़ार कर रहा है।",
    "queue.dismissedNote": "जाँच कर क्लियर किया गया: नाम संदिग्ध लगा, पर लाए गए पेज पर फ़िशिंग का कोई सबूत नहीं मिला। यहाँ किसी पर आरोप नहीं है।",
    "queue.oneCampaign": "यहाँ के सभी पुष्ट डोमेन एक ही अभियान के हैं — एक ही ऑपरेटर का जुड़ा बुनियादी ढाँचा। ग्राफ़ देखने के लिए # खोलें।",
    "queue.nCampaigns": "{n} अभियानों में समूहित। एक ही # वाली पंक्तियाँ एक ऑपरेटर का ढाँचा हैं; ग्राफ़ देखने के लिए # खोलें।",
    "col.time": "समय", "col.domain": "डोमेन", "col.campaign": "अभियान", "col.score": "स्कोर",
    "col.brand": "मिला ब्रांड", "col.triageScore": "ट्राइएज स्कोर", "col.signals": "संकेत", "col.source": "स्रोत",
    "col.status": "स्थिति",
    "status.candidate": "संदिग्ध", "status.confirmed": "पुष्ट", "status.dismissed": "खारिज",
    "status.unreachable": "अगम्य",
    "voice.on": "वॉइस अलर्ट चालू", "voice.off": "वॉइस अलर्ट बंद",
    "alert.confirmed": "सावधान। एक फ़िशिंग डोमेन की पुष्टि हुई है।",
    "landing.signin": "साइन इन", "landing.readonly": "केवल पढ़ने के लिए", "landing.try": "कंसोल आज़माएँ",
  },
};

type Vars = Record<string, string | number>;
interface I18n { lang: Lang; setLang: (l: Lang) => void; t: (key: string, vars?: Vars) => string }
const I18nContext = createContext<I18n | null>(null);

function fill(s: string, vars?: Vars): string {
  return vars ? s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m)) : s;
}

function initialLang(): Lang {
  const stored = typeof localStorage !== "undefined" ? localStorage.getItem(STORE_KEY) : null;
  return stored === "te" || stored === "hi" || stored === "en" ? stored : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);
  useEffect(() => {
    document.documentElement.lang = lang;
    try { localStorage.setItem(STORE_KEY, lang); } catch { /* private mode: language just resets next visit */ }
  }, [lang]);
  useEffect(() => watchTranslation(document.body, lang === "te" ? TE : lang === "hi" ? HI : null), [lang]);
  const t = useCallback((key: string, vars?: Vars) => fill(DICT[lang][key] ?? DICT.en[key] ?? key, vars), [lang]);
  const value = useMemo(() => ({ lang, setLang: setLangState, t }), [lang, t]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

/** Fallback for code rendered without the provider (unit tests, isolated stories): English, no switching. The real
 *  app always wraps in <I18nProvider> (main.tsx), so this never degrades the product. */
const DEFAULT_I18N: I18n = { lang: "en", setLang: () => {}, t: (key, vars) => fill(DICT.en[key] ?? key, vars) };

export function useT(): I18n {
  return useContext(I18nContext) ?? DEFAULT_I18N;
}

/** Speak a line in the active language. Best-effort — if the browser has no voice for te/hi it falls back to its
 *  default, and if Web Speech is absent it is a no-op. Must be called from a user gesture the first time. */
export function speak(text: string, lang: Lang): void {
  const synth = typeof window !== "undefined" ? window.speechSynthesis : undefined;
  if (!synth) return;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = BCP47[lang];
  const voice = synth.getVoices().find((v) => v.lang === BCP47[lang]) ?? synth.getVoices().find((v) => v.lang.startsWith(lang));
  if (voice) u.voice = voice;
  synth.speak(u);
}
