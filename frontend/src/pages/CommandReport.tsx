import { useState } from "react";
import { downloadWithQuery } from "../api/client";
import { useFetch } from "../api/useFetch";
import { ErrorNotice, Loading, Notice, PageHeader } from "../components/ui";
import { UnitPicker } from "../components/UnitPicker";
import { useI18n } from "../i18n";

interface Section { heading: string; note?: string; columns?: string[]; rows: string[][] }
interface Report { unit: { id: string; code: string; name_en: string; name_so: string }; from: string; to: string; sections: Section[] }

const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };

/** The weekly command report on screen, with the same figures as the PDF for the Police Command. Counts only. */
export function CommandReport() {
  const { t } = useI18n();
  const [unit, setUnit] = useState("");
  const [week, setWeek] = useState(today());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const query: Record<string, string> = { week_ending: week, ...(unit ? { org_unit: unit } : {}) };
  const report = useFetch<Report>("/command-report/", query);

  async function pdf() {
    setBusy(true);
    setError(null);
    try { await downloadWithQuery("/command-report/pdf/", query, `command-report-${week}.pdf`); } catch (e) { setError(e); } finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader title={t("cr.title")} subtitle={t("cr.subtitle")} />
      <Notice kind="info">{t("cr.privacy")}</Notice>
      <section className="card" style={{ display: "flex", gap: 16, flexWrap: "wrap", alignItems: "flex-end" }}>
        <UnitPicker label={t("cr.unit")} value={unit} onChange={(id) => setUnit(id)} />
        <label>{t("cr.weekEnding")}<br /><input type="date" value={week} max={today()} onChange={(e) => e.target.value && setWeek(e.target.value)} /></label>
        <button type="button" disabled={busy} onClick={() => void pdf()}>{busy ? t("cr.busy") : t("cr.download")}</button>
      </section>
      <ErrorNotice error={report.error ?? error} />
      {report.loading && <Loading variant="table" />}
      {report.data && <p className="muted">{report.data.unit.name_en}: {report.data.from} - {report.data.to}</p>}
      {(report.data?.sections ?? []).map((s) => (
        <section className="card" key={s.heading} style={{ overflowX: "auto" }}>
          <h2>{s.heading}</h2>
          {s.note && <p className="muted">{s.note}</p>}
          <table className="table">
            <caption className="sr-only">{s.heading}</caption>
            {s.columns && <thead><tr>{s.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>}
            <tbody>{s.rows.map((r, i) => <tr key={i}>{r.map((c, j) => (j === 0 ? <td key={j}>{c}</td> : <td key={j}><strong>{c}</strong></td>))}</tr>)}</tbody>
          </table>
        </section>
      ))}
    </>
  );
}
