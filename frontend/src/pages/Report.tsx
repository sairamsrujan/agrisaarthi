import { useEffect, useState } from "react";
import { api } from "../api";
import { useLang } from "../i18n";
import { Card, PageTitle, Spinner } from "../components/ui";

const pct = (x?: number | null) => (x == null ? "–" : `${(x * 100).toFixed(1)}%`);
const SET_NAMES: Record<string, string> = {
  lab: "Lab photos (PlantVillage)", field_all: "All field photos", field_plantdoc: "PlantDoc", field_plantwild: "PlantWild",
  field_pldd_up: "PLDD-UP (Uttar Pradesh)", field_tomato_village: "Tomato-Village (Rajasthan)", unseen_source_peru: "Peru (source never trained on)",
};

export default function ReportPage() {
  const { t } = useLang();
  const [r, setR] = useState<Record<string, any> | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { api.report().then(setR).catch(() => setFailed(true)); }, []);
  if (failed) return <Card className="text-danger">{t("errServer")}</Card>;
  if (!r) return <Spinner />;
  const test = r.model.test;
  const sets: Record<string, any> = test?.sets ?? {};
  const other = test?.not_supported;
  const tiles = [
    ["Lab accuracy", pct(sets.lab?.accuracy)],
    ["Field accuracy", pct(sets.field_all?.accuracy)],
    ["Unseen source", pct(sets.unseen_source_peru?.accuracy)],
    ["Not-supported refused", pct(other?.refused_share)],
    ["Calibration error (field)", sets.field_all ? sets.field_all.ece.toFixed(3) : "–"],
  ];
  return (
    <>
      <PageTitle title={t("reportTitle")} lead={t("reportLead")} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {tiles.map(([k, v]) => (
          <Card key={k} className="p-4 md:p-4"><div className="text-xs text-muted">{k}</div><div className="mt-1 font-serif text-2xl font-semibold tabular-nums">{v}</div></Card>
        ))}
      </div>

      <Card className="mt-5 overflow-x-auto">
        <h2 className="font-serif text-xl font-semibold">Test sets</h2>
        <p className="mt-1 text-sm text-muted">
          Model {r.model.arch} · {r.model.classes.length} answers · threshold {r.model.threshold ? r.model.threshold.toFixed(2) : "0.70 (default)"}
          {r.model.temperature ? ` · temperature ${r.model.temperature.toFixed(2)}` : ""}
        </p>
        {test ? (
          <table className="mt-4 w-full min-w-[640px] text-sm">
            <thead className="text-left text-muted"><tr className="border-b border-line">
              {["Test set", "Photos", "Accuracy", "Macro-F1", "Answered", "Correct when answered", "ECE"].map((h) => <th key={h} className="py-2 pr-3 font-semibold">{h}</th>)}
            </tr></thead>
            <tbody className="tabular-nums">
              {Object.entries(sets).map(([name, s]) => (
                <tr key={name} className="border-b border-line/70">
                  <td className="py-2 pr-3">{SET_NAMES[name] ?? name}</td><td className="pr-3">{s.photos}</td><td className="pr-3">{pct(s.accuracy)}</td>
                  <td className="pr-3">{pct(s.macro_f1)}</td><td className="pr-3">{pct(s.answered_share)}</td><td className="pr-3">{pct(s.accuracy_when_answered)}</td><td>{s.ece.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="mt-3 text-sm text-muted">This model has not been evaluated yet.</p>}
        {sets.field_all && sets.field_pldd_up && (
          <p className="mt-4 text-sm text-muted">
            PLDD-UP is {sets.field_pldd_up.photos} of the {sets.field_all.photos} field test photos, so "All field photos" leans on it. PlantDoc and PlantWild are the harder field sets.
          </p>
        )}
        {other && <p className="mt-2 text-sm">Not supported: {other.photos} photos, {pct(other.refused_share)} refused; unseen crops {pct(other.unseen_crops_refused_share)} refused; AUROC {other.auroc_other_vs_known}.</p>}
      </Card>

      {test && (
        <div className="mt-5 grid gap-5 md:grid-cols-2">
          {["confusion_field", "confusion_lab", "risk_coverage", "reliability_field"].map((f) => (
            <Card key={f} className="p-3 md:p-3"><img src={`/api/report/figures/${f}`} alt={f.replace("_", " ")} className="w-full rounded-lg" loading="lazy" /></Card>
          ))}
        </div>
      )}

      {r.comparison?.length > 0 && (
        <Card className="mt-5 overflow-x-auto">
          <h2 className="font-serif text-xl font-semibold">Model comparison</h2>
          <p className="mt-1 text-sm text-muted">Every model gets the same training budget and the same test photos. The main model (bold) has the best validation score; test photos are only used to report results.</p>
          <table className="mt-4 w-full min-w-[760px] text-sm">
            <thead className="text-left text-muted"><tr className="border-b border-line">
              {["Model", "Params (M)", "CPU ms/photo", "Lab", "Field", "Unseen source", "Field ECE", "Not supported refused", "AUROC"].map((h) => <th key={h} className="py-2 pr-3 font-semibold">{h}</th>)}
            </tr></thead>
            <tbody className="tabular-nums">
              {r.comparison.map((m: Record<string, any>) => (
                <tr key={m.model} className={`border-b border-line/70 ${m.chosen ? "font-semibold" : ""}`}>
                  <td className="py-2 pr-3">{m.title}</td><td className="pr-3">{m.parameters_millions ?? "–"}</td><td className="pr-3">{m.cpu_ms_per_photo ?? "–"}</td>
                  <td className="pr-3">{pct(m.lab_accuracy)}</td><td className="pr-3">{pct(m.field_accuracy)}</td><td className="pr-3">{pct(m.unseen_source_accuracy)}</td>
                  <td className="pr-3">{m.field_ece.toFixed(3)}</td><td className="pr-3">{pct(m.not_supported_refused)}</td><td>{m.auroc.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {r.retrieval && (
        <Card className="mt-5">
          <h2 className="font-serif text-xl font-semibold">Knowledge search (RAG)</h2>
          <div className="mt-3 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
            <div><div className="text-muted">Questions</div><b>{r.retrieval.questions}</b></div>
            <div><div className="text-muted">Right disease first</div><b>{pct(r.retrieval.right_disease_first)}</b></div>
            <div><div className="text-muted">In top 5</div><b>{pct(r.retrieval.right_disease_in_top_5)}</b></div>
            <div><div className="text-muted">Mean reciprocal rank</div><b>{r.retrieval.mean_reciprocal_rank}</b></div>
          </div>
        </Card>
      )}

      {r.qa && (
        <Card className="mt-5">
          <h2 className="font-serif text-xl font-semibold">Questions and answers (RAG)</h2>
          <p className="mt-1 text-sm text-muted">{r.qa.questions} test questions, {r.qa.unanswerable} of them not answerable from the knowledge base.</p>
          <div className="mt-3 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
            <div><div className="text-muted">Right source first</div><b>{pct(r.qa.right_file_first)}</b></div>
            <div><div className="text-muted">Unanswerable refused</div><b>{pct(r.qa.unanswerable_refused_end_to_end)}</b></div>
            <div><div className="text-muted">Answerable wrongly refused</div><b>{pct(r.qa.answerable_wrongly_refused_by_search)}</b></div>
            <div><div className="text-muted">AI answer lines grounded</div><b>{pct(r.qa.llm_answers_grounded_share)}</b></div>
          </div>
        </Card>
      )}
    </>
  );
}
