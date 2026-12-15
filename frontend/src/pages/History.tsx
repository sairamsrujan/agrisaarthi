import { useEffect, useState } from "react";
import { api, plainLabel, type HistoryItem } from "../api";
import { useLang } from "../i18n";
import { Card, PageTitle, Spinner, StatusBadge } from "../components/ui";

export default function HistoryPage() {
  const { lang, t } = useLang();
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { api.history(lang).then(setItems).catch(() => setItems([])); }, [lang]);

  return (
    <>
      <PageTitle title={t("historyTitle")} />
      {items === null ? <Spinner /> : items.length === 0 ? <Card className="text-muted">{t("historyEmpty")}</Card> : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {items.map((d) => (
            <li key={d.id}>
              <button onClick={() => setOpen(open === d.id ? null : d.id)} className="w-full text-left">
                <Card className="flex gap-4 p-3 md:p-3 hover:border-muted">
                  <img src={api.photoUrl(d.id)} alt="" loading="lazy" className="size-20 shrink-0 rounded-lg object-cover" />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2"><StatusBadge status={d.status} />
                      {d.request_status && <span className="text-xs text-muted">{d.request_status === "answered" ? t("answered") : t("waiting")}</span>}</div>
                    <div className="mt-1 truncate font-semibold">{d.name ?? plainLabel(d.label)}</div>
                    <div className="text-sm text-muted">{Math.round(d.confidence * 100)}% · {new Date(d.time).toLocaleString()}</div>
                  </div>
                </Card>
              </button>
              {open === d.id && d.expert_reply && (
                <div className="mx-3 mt-2 rounded-xl bg-leaf-tint px-4 py-3 text-sm">
                  <div className="font-semibold text-leaf-dark">{t("answered")}</div>
                  <p className="mt-1 whitespace-pre-line">{d.expert_reply}</p>
                </div>
              )}
              {open === d.id && d.result.advice && (
                <ol className="mx-3 mt-2 list-decimal pl-5 text-sm">{d.result.advice.steps.map((s, i) => <li key={i} className="mb-1">{s}</li>)}</ol>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
