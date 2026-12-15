import { useCallback, useEffect, useState } from "react";
import { api, plainLabel, type ExpertRequest } from "../api";
import { useLang } from "../i18n";
import { Button, Card, PageTitle, Spinner } from "../components/ui";

const FILTERS = ["waiting", "answered", ""] as const;

export default function ExpertPage() {
  const { t } = useLang();
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("waiting");
  const [items, setItems] = useState<ExpertRequest[] | null>(null);
  const load = useCallback(() => { api.expertList(filter || undefined).then(setItems).catch(() => setItems([])); }, [filter]);
  useEffect(load, [load]);

  return (
    <>
      <PageTitle title={t("expertDeskTitle")} lead={t("expertDeskLead")} />
      <div role="tablist" className="mb-4 flex gap-1 rounded-xl border border-line bg-card p-1 w-fit">
        {FILTERS.map((f) => (
          <button key={f || "all"} role="tab" aria-selected={filter === f} onClick={() => setFilter(f)}
            className={`min-h-10 rounded-lg px-4 text-sm ${filter === f ? "bg-leaf text-white" : "text-muted"}`}>
            {f === "waiting" ? t("waiting") : f === "answered" ? t("answered") : t("all")}
          </button>
        ))}
      </div>
      {items === null ? <Spinner /> : items.length === 0 ? <Card className="text-muted">{t("deskEmpty")}</Card> : (
        <div className="flex flex-col gap-4">{items.map((r) => <RequestCard key={r.id} r={r} onDone={load} />)}</div>
      )}
    </>
  );
}

function RequestCard({ r, onDone }: { r: ExpertRequest; onDone: () => void }) {
  const { t } = useLang();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  async function send() {
    setBusy(true);
    try { await api.reply(r.id, text); onDone(); } finally { setBusy(false); }
  }
  return (
    <Card className="grid gap-4 md:grid-cols-[180px_1fr]">
      <img src={api.photoUrl(r.diagnosis_id)} alt="" className="aspect-square w-full rounded-xl object-cover" />
      <div className="min-w-0">
        <div className="text-xs text-muted">{r.id} · {new Date(r.time).toLocaleString()} · {r.language}</div>
        <div className="mt-1"><span className="text-sm text-muted">{t("modelGuess")}: </span>
          <b>{plainLabel(r.label)}</b> <span className="text-muted">({Math.round(r.confidence * 100)}%)</span></div>
        {r.note && <p className="mt-2 rounded-lg bg-paper p-3 text-sm"><b>{t("farmerNote")}:</b> {r.note}</p>}
        {r.status === "answered" ? (
          <p className="mt-3 rounded-lg bg-leaf-tint p-3 text-sm"><b>{t("answered")}:</b> {r.reply}</p>
        ) : (
          <div className="mt-3">
            <label className="text-sm font-semibold" htmlFor={`reply-${r.id}`}>{t("reply")}</label>
            <textarea id={`reply-${r.id}`} value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={2000}
              className="mt-1 w-full rounded-xl border border-line p-3 outline-none focus:border-leaf" />
            <Button onClick={send} disabled={busy || !text.trim()} className="mt-2">{t("sendReply")}</Button>
          </div>
        )}
      </div>
    </Card>
  );
}
