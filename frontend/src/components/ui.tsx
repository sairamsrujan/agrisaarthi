import { useEffect, useRef, useState, type ReactNode } from "react";
import { Volume2, Square } from "lucide-react";
import { LANGS, useLang } from "../i18n";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-2xl border border-line bg-card p-5 md:p-6 ${className}`}>{children}</section>;
}

export function PageTitle({ title, lead }: { title: string; lead?: string }) {
  return (
    <div className="mb-5">
      <h1 className="font-serif text-[28px] font-semibold leading-tight tracking-tight text-ink md:text-[32px]">{title}</h1>
      {lead && <p className="mt-1.5 max-w-[62ch] text-muted">{lead}</p>}
    </div>
  );
}

export function Button({ children, variant = "primary", className = "", ...rest }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" | "outline" }) {
  const look = {
    primary: "bg-leaf text-white hover:bg-leaf-dark disabled:bg-line disabled:text-muted",
    quiet: "bg-leaf-tint text-leaf-dark hover:bg-[#d5e6d8]",
    outline: "border border-line bg-card text-ink hover:border-muted",
  }[variant];
  return (
    <button {...rest} className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-5 font-semibold transition-colors disabled:cursor-not-allowed ${look} ${className}`}>
      {children}
    </button>
  );
}

/** Confidence bar with a tick at the level needed before the app gives advice. */
export function ConfidenceMeter({ value, threshold }: { value: number; threshold: number }) {
  const { t } = useLang();
  const pct = Math.round(value * 100);
  const enough = value >= threshold;
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="text-muted">{t("sure")}</span>
        <span className="font-serif text-2xl font-semibold tabular-nums">{pct}%</span>
      </div>
      <div className="relative mt-1.5 h-2.5 rounded-full bg-[#e7e4da]" role="meter" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className={`h-full rounded-full ${enough ? "bg-leaf" : "bg-turmeric"}`} style={{ width: `${pct}%` }} />
        <div className="absolute -top-1 h-[18px] w-0.5 bg-ink" style={{ left: `${threshold * 100}%` }} title={t("needed")} />
      </div>
      <div className="mt-1 text-xs text-muted" style={{ paddingLeft: `max(0px, calc(${threshold * 100}% - 3rem))` }}>
        {t("needed")} {Math.round(threshold * 100)}%
      </div>
    </div>
  );
}

/** Photo and heatmap on top of each other; a handle reveals one or the other. */
export function CompareSlider({ photo, heatmap }: { photo: string; heatmap: string }) {
  const { t } = useLang();
  const [split, setSplit] = useState(50);
  return (
    <figure>
      <div className="relative aspect-square overflow-hidden rounded-xl bg-paper select-none">
        <img src={heatmap} alt={t("heatmap")} className="absolute inset-0 h-full w-full object-cover" draggable={false} />
        <img src={photo} alt={t("photo")} className="absolute inset-0 h-full w-full object-cover" draggable={false}
          style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }} />
        <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-white shadow" style={{ left: `${split}%` }} />
        <span className="absolute left-2 top-2 rounded-md bg-ink/70 px-2 py-0.5 text-xs text-white">{t("photo")}</span>
        <span className="absolute right-2 top-2 rounded-md bg-ink/70 px-2 py-0.5 text-xs text-white">{t("heatmap")}</span>
        <input type="range" min={0} max={100} value={split} onChange={(e) => setSplit(+e.target.value)}
          aria-label={t("slide")} className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0" />
      </div>
      <figcaption className="mt-1.5 text-xs text-muted">{t("slide")}</figcaption>
    </figure>
  );
}

/** Reads lines aloud with the device's own voice for the chosen language. */
export function ListenButton({ lines }: { lines: string[] }) {
  const { lang, t } = useLang();
  const [speaking, setSpeaking] = useState(false);
  const [note, setNote] = useState("");
  const said = useRef(0);
  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  useEffect(() => { window.speechSynthesis?.cancel(); setSpeaking(false); setNote(""); }, [lang, lines]);

  function toggle() {
    const synth = window.speechSynthesis;
    if (!synth) return setNote(t("noVoice"));
    if (speaking) { synth.cancel(); return setSpeaking(false); }
    const code = LANGS.find((l) => l.id === lang)!.speech;
    const voice = synth.getVoices().find((v) => v.lang.replace("_", "-").startsWith(code.slice(0, 2)));
    if (!voice) return setNote(t("noVoice"));
    const run = ++said.current;
    lines.forEach((line, i) => {   // one line at a time: long texts get cut off in some browsers
      const u = new SpeechSynthesisUtterance(line);
      u.voice = voice; u.lang = voice.lang; u.rate = 0.92;
      if (i === lines.length - 1) u.onend = () => run === said.current && setSpeaking(false);
      synth.speak(u);
    });
    setSpeaking(true);
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button variant="quiet" onClick={toggle} className="min-h-10 px-4 text-sm">
        {speaking ? <Square size={16} /> : <Volume2 size={17} />} {speaking ? t("stop") : t("listen")}
      </Button>
      {note && <span role="status" className="text-sm text-muted">{note}</span>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useLang();
  const look = status === "ok" ? ["bg-leaf-tint text-leaf-dark", t("statusOk")]
    : status === "not_supported" ? ["bg-soil-tint text-soil", t("statusOther")]
    : ["bg-turmeric-tint text-turmeric", t("statusUncertain")];
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${look[0]}`}>{look[1]}</span>;
}

export function Spinner() {
  return <span className="inline-block size-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />;
}
