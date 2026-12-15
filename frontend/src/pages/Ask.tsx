import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ArrowUp, BookOpen, X } from "lucide-react";
import { api, type Answer } from "../api";
import { useLang } from "../i18n";
import { Card, ListenButton, PageTitle, Spinner } from "../components/ui";

type Turn = { question: string; answer?: Answer; error?: boolean };

export default function AskPage() {
  const { lang, t } = useLang();
  const [params, setParams] = useSearchParams();
  const label = params.get("label");
  const topic = params.get("name");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  // Braces matter: newer browsers return a Promise from scrollIntoView, and React would call it as a cleanup.
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    setText("");
    setBusy(true);
    setTurns((all) => [...all, { question: q }]);
    try {
      const answer = await api.ask(q, lang, label);
      setTurns((all) => all.map((x, i) => (i === all.length - 1 ? { ...x, answer } : x)));
    } catch {
      setTurns((all) => all.map((x, i) => (i === all.length - 1 ? { ...x, error: true } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100dvh-10rem)] flex-col">
      <PageTitle title={t("askTitle")} lead={t("askLead")} />
      {label && (
        <div className="mb-4 flex w-fit items-center gap-2 rounded-full bg-leaf-tint py-1 pl-3 pr-1 text-sm text-leaf-dark">
          {t("askAboutDisease")}: <b>{topic ?? label}</b>
          <button aria-label={t("clear")} onClick={() => setParams({})} className="grid size-7 place-items-center rounded-full hover:bg-white/70"><X size={15} /></button>
        </div>
      )}

      <div className="flex flex-1 flex-col gap-5">
        {turns.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {t("suggestions").map((s) => (
              <button key={s} onClick={() => ask(s)} className="rounded-full border border-line bg-card px-4 py-2 text-left text-sm hover:border-leaf">{s}</button>
            ))}
          </div>
        )}
        {turns.map((turn, i) => (
          <div key={i} className="flex flex-col gap-3">
            <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-leaf px-4 py-2.5 text-white">{turn.question}</div>
            {turn.answer ? <AnswerCard a={turn.answer} /> : turn.error ? (
              <p className="text-sm font-semibold text-danger">{t("errServer")}</p>
            ) : (
              <p className="flex items-center gap-2 text-sm text-muted"><Spinner />{t("thinking")}</p>
            )}
          </div>
        ))}
        <div ref={end} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); ask(text); }}
        className="sticky bottom-20 mt-6 flex items-end gap-2 rounded-2xl border border-line bg-card p-2 shadow-sm md:bottom-4">
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={1} maxLength={500}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(text); } }}
          placeholder={t("askPlaceholder")} aria-label={t("askPlaceholder")}
          className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 outline-none" />
        <button type="submit" disabled={busy || !text.trim()} aria-label={t("askSend")}
          className="grid size-11 shrink-0 place-items-center rounded-xl bg-leaf text-white disabled:bg-line disabled:text-muted">
          <ArrowUp size={20} />
        </button>
      </form>
    </div>
  );
}

/** One answer: text with [1] markers, then the numbered sources it used. */
function AnswerCard({ a }: { a: Answer }) {
  const { t } = useLang();
  const parts = a.answer.split(/(\[\d+\])/g);
  return (
    <Card className={`max-w-[92%] ${a.refused ? "bg-turmeric-tint" : ""}`}>
      <p className="whitespace-pre-line">
        {parts.map((p, i) => /^\[\d+\]$/.test(p)
          ? <sup key={i} className="mx-0.5 rounded bg-leaf-tint px-1 text-[11px] font-semibold text-leaf-dark">{p.slice(1, -1)}</sup>
          : <span key={i}>{p}</span>)}
      </p>
      {a.citations.length > 0 && (
        <div className="mt-4 border-t border-line pt-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted"><BookOpen size={14} />{t("sources")}</div>
          <ol className="flex flex-col gap-2">
            {a.citations.map((c) => (
              <li key={c.n} className="flex gap-2.5 text-sm">
                <span className="grid size-5 shrink-0 place-items-center rounded bg-leaf-tint text-[11px] font-semibold text-leaf-dark">{c.n}</span>
                <span><b className="font-semibold">{c.title}</b> · {c.section}<br />
                  <a href={c.url} target="_blank" rel="noopener noreferrer" className="text-muted underline underline-offset-2">{c.source}</a></span>
              </li>
            ))}
          </ol>
        </div>
      )}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <ListenButton lines={[a.answer.replace(/\[\d+\]/g, "")]} />
        <span className="text-xs text-muted">{t("writtenBy")}: {a.written_by === "pre-written" ? t("prewritten") : a.written_by}</span>
      </div>
    </Card>
  );
}
