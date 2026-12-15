import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, CloudRain, Droplets, ImagePlus, MessagesSquare, Phone, RotateCcw, Send, Thermometer } from "lucide-react";
import { api, ApiError, plainLabel, type Diagnosis } from "../api";
import { useLang, type TextKey } from "../i18n";
import { Button, Card, CompareSlider, ConfidenceMeter, ListenButton, PageTitle, Spinner, StatusBadge } from "../components/ui";

const CROP_KEY: Record<string, string> = { tomato: "🍅", potato: "🥔", pepper: "🫑" };

export default function DiagnosePage() {
  const { lang, t } = useLang();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [place, setPlace] = useState(() => localStorage.getItem("place") ?? "");
  const [result, setResult] = useState<Diagnosis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<TextKey | null>(null);
  const [dragging, setDragging] = useState(false);
  const camera = useRef<HTMLInputElement>(null);
  const gallery = useRef<HTMLInputElement>(null);
  const resultTop = useRef<HTMLDivElement>(null);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  // Changing the language asks again, so the advice comes in the new language.
  useEffect(() => { if (result && file) check(); /* eslint-disable-line */ }, [lang]);

  function pick(f: File | undefined) {
    if (!f) return;
    setFile(f);
    setPreview(URL.createObjectURL(f));
    setResult(null);
    setError(null);
  }

  async function check() {
    if (!file) return setError("errPhoto");
    setBusy(true);
    setError(null);
    localStorage.setItem("place", place);
    try {
      const r = await api.diagnose(file, lang, place);
      setResult(r);
      requestAnimationFrame(() => resultTop.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (e) {
      setError((e instanceof ApiError && ["not_a_photo", "photo_too_big"].includes(e.message) ? e.message : "errServer") as TextKey);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setFile(null); setPreview(""); setResult(null); setError(null);
  }

  return (
    <>
      <PageTitle title={t("diagnoseTitle")} lead={t("diagnoseLead")} />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,380px)_minmax(0,1fr)] lg:items-start">
        <Card className="lg:sticky lg:top-6">
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files[0]); }}
            className={`relative grid aspect-[16/10] sm:aspect-[4/3] place-items-center overflow-hidden rounded-xl border-2 border-dashed ${dragging ? "border-leaf bg-leaf-tint" : "border-line bg-paper"}`}>
            {preview ? <img src={preview} alt={t("photo")} className="h-full w-full object-cover" />
              : <div className="px-6 text-center text-muted"><ImagePlus className="mx-auto mb-2" size={34} strokeWidth={1.5} /><span className="text-sm">{t("dropHint")}</span></div>}
          </div>
          <input ref={camera} type="file" accept="image/*" capture="environment" hidden onChange={(e) => pick(e.target.files?.[0])} />
          <input ref={gallery} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files?.[0])} data-testid="gallery" />
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Button variant="outline" onClick={() => camera.current?.click()} className="px-3 text-sm"><Camera size={18} />{t("takePhoto")}</Button>
            <Button variant="outline" onClick={() => gallery.current?.click()} className="px-3 text-sm"><ImagePlus size={18} />{t("choosePhoto")}</Button>
          </div>
          <p className="mt-2 text-xs text-muted">{t("photoTips")}</p>

          <label className="mt-5 block text-sm font-semibold" htmlFor="place">{t("town")}</label>
          <input id="place" value={place} onChange={(e) => setPlace(e.target.value)} maxLength={80} autoComplete="address-level2"
            className="mt-1.5 min-h-12 w-full rounded-xl border border-line bg-card px-3.5 outline-none focus:border-leaf" />
          <p className="mt-1 text-xs text-muted">{t("townHint")}</p>

          <Button onClick={check} disabled={busy} className="mt-5 w-full">
            {busy ? <><Spinner />{t("checking")}</> : t("check")}
          </Button>
          {error && <p role="alert" className="mt-3 text-sm font-semibold text-danger">{t(error) as string}</p>}
        </Card>

        <div ref={resultTop} className="scroll-mt-20 min-w-0">
          {result ? <Result result={result} photo={preview} onReset={reset} /> : <EmptyState busy={busy} />}
        </div>
      </div>
    </>
  );
}

function EmptyState({ busy }: { busy: boolean }) {
  const { t } = useLang();
  return (
    <Card className="grid min-h-64 place-items-center border-dashed bg-transparent text-center">
      <div className="max-w-sm text-muted">
        {busy ? <><Spinner /> <span className="ml-2">{t("checking")}</span></> : (
          <>
            <div className="mb-3 flex justify-center gap-3 text-3xl" aria-hidden>🍅 🥔 🫑</div>
            <p className="text-sm">{t("photoTips")}</p>
          </>
        )}
      </div>
    </Card>
  );
}

function Result({ result, photo, onReset }: { result: Diagnosis; photo: string; onReset: () => void }) {
  const { t } = useLang();
  const navigate = useNavigate();
  const ok = result.status === "ok";
  const title = result.status === "not_supported" ? t("otherTitle") : (result.name ?? plainLabel(result.label));
  return (
    <div className="flex flex-col gap-5">
      <Card>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={result.status} />
          {result.crop && <span className="text-sm text-muted">{CROP_KEY[result.crop]} {t(`crop_${result.crop}` as TextKey) as string}</span>}
        </div>
        <h2 className="mt-2 font-serif text-2xl font-semibold leading-snug md:text-[28px]">{title}</h2>
        {result.status !== "not_supported" && <div className="mt-4"><ConfidenceMeter value={result.confidence} threshold={result.threshold} /></div>}

        {!ok && <ExpertPanel result={result} />}

        {result.alternatives.length > 0 && result.status !== "not_supported" && (
          <p className="mt-4 text-sm text-muted">
            {t("couldBe")}: {result.alternatives.map((a) => `${a.name ?? plainLabel(a.label)} (${Math.round(a.confidence * 100)}%)`).join(", ")}
          </p>
        )}
      </Card>

      <div className="grid gap-5 md:grid-cols-2">
        <Card className="p-3 md:p-3"><CompareSlider photo={photo} heatmap={result.heatmap} /></Card>
        <div className="flex flex-col gap-5">
          {result.severity && ok && <Severity s={result.severity} />}
          {result.weather && <WeatherCard r={result} />}
        </div>
      </div>

      {result.advice && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-serif text-xl font-semibold">{t("whatToDo")}</h3>
            <ListenButton lines={[title, ...result.advice.steps, ...result.advice.weather_tips]} />
          </div>
          <ol className="mt-4 flex flex-col gap-3">
            {result.advice.steps.map((s, i) => (
              <li key={i} className="flex gap-3">
                <span className="grid size-7 shrink-0 place-items-center rounded-full bg-leaf-tint text-sm font-semibold text-leaf-dark">{i + 1}</span>
                <span className="pt-0.5">{s}</span>
              </li>
            ))}
          </ol>
          <div className="mt-5 border-t border-line pt-4 text-sm text-muted">
            <p>{t("basedOn")}: {result.advice.sources.map(([title, url], i) => (
              <span key={url}>{i > 0 && "; "}<a href={url} target="_blank" rel="noopener noreferrer" className="text-leaf underline underline-offset-2">{title}</a></span>
            ))}</p>
            <p className="mt-1">{t("writtenBy")}: {result.advice.written_by === "pre-written" ? t("prewritten") : result.advice.written_by}</p>
          </div>
          <Button variant="quiet" className="mt-4" onClick={() => navigate(`/ask?label=${encodeURIComponent(result.label)}&name=${encodeURIComponent(title)}`)}>
            <MessagesSquare size={18} />{t("askAbout")}
          </Button>
        </Card>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted">{t("disclaimer")}</p>
        <Button variant="outline" onClick={onReset}><RotateCcw size={17} />{t("another")}</Button>
      </div>
    </div>
  );
}

function Severity({ s }: { s: NonNullable<Diagnosis["severity"]> }) {
  const { t } = useLang();
  const colour = s.level === "mild" ? "bg-leaf" : s.level === "moderate" ? "bg-turmeric" : "bg-danger";
  return (
    <Card>
      <div className="text-sm text-muted">{t("severity")}</div>
      <div className="mt-1 font-serif text-2xl font-semibold">{t(s.level)} · {s.percent}%</div>
      <div className="mt-2 h-2.5 rounded-full bg-[#e7e4da]"><div className={`h-full rounded-full ${colour}`} style={{ width: `${Math.min(100, s.percent)}%` }} /></div>
      <p className="mt-2 text-xs text-muted">{t("severityNote")}</p>
    </Card>
  );
}

function WeatherCard({ r }: { r: Diagnosis }) {
  const { t } = useLang();
  const w = r.weather!;
  return (
    <Card>
      <div className="text-sm text-muted">{t("weather")} · {w.place}</div>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[15px]">
        <span className="flex items-center gap-1.5"><Thermometer size={17} />{Math.round(w.temperature)}°C</span>
        <span className="flex items-center gap-1.5"><Droplets size={17} />{w.humidity}%</span>
        <span className="flex items-center gap-1.5"><CloudRain size={17} />{w.rain_mm} mm</span>
      </div>
      {r.advice?.weather_tips.map((tip) => <p key={tip} className="mt-2 text-sm">{tip}</p>)}
    </Card>
  );
}

function ExpertPanel({ result }: { result: Diagnosis }) {
  const { t } = useLang();
  const [note, setNote] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const other = result.status === "not_supported";
  async function send() {
    setBusy(true);
    try { setSent((await api.sendToExpert(result.id, note)).number); } finally { setBusy(false); }
  }
  return (
    <div className={`mt-4 rounded-xl p-4 ${other ? "bg-soil-tint" : "bg-turmeric-tint"}`}>
      {!other && <p className="font-semibold text-turmeric">{t("uncertainTitle")}</p>}
      <p className="mt-1 max-w-[62ch] text-[15px]">{other ? t("otherBody") : t("uncertainBody")}</p>
      {!other && (sent ? <p role="status" className="mt-3 font-semibold text-leaf-dark">{t("sent")} {sent}</p> : (
        <div className="mt-3">
          <label htmlFor="note" className="text-sm">{t("expertNote")}</label>
          <textarea id="note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} rows={2}
            className="mt-1 w-full rounded-xl border border-line bg-card p-3 outline-none focus:border-leaf" />
          <div className="mt-2 flex flex-wrap gap-2">
            <Button onClick={send} disabled={busy}><Send size={17} />{t("send")}</Button>
            <a href="tel:18001801551" className="inline-flex min-h-12 items-center gap-2 rounded-xl border border-line bg-card px-4 font-semibold"><Phone size={17} className="shrink-0" /><span>{t("call")} <span className="whitespace-nowrap">1800-180-1551</span></span></a>
          </div>
        </div>
      ))}
    </div>
  );
}
