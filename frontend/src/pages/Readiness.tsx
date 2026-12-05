import { useState } from "react";
import { useFetch } from "../api/useFetch";
import { Chip, EmptyState, ErrorNotice, Loading, Notice, PageHeader } from "../components/ui";
import { UnitPicker } from "../components/UnitPicker";
import { useI18n } from "../i18n";
import { formatDateTime } from "../lib/format";

interface Counts { serving: number; on_duty: number; armed_on_duty: number; unarmed_on_duty: number; standby: number; not_on_shift: number; armed_not_on_duty: number }
interface Row extends Counts { unit: { id: string; code: string; name_en: string; name_so: string }; directly_in_unit: boolean }
interface Readiness { unit: { code: string; name_en: string; name_so: string }; as_of: string; shift: "day" | "night"; day_hours: [number, number]; rows: Row[]; totals: Counts }

/** Who is on duty right now and who is armed, unit by unit. Counts only; the roster and the weapon register are on their own pages. */
export function ReadinessPage() {
  const { t, lang } = useI18n();
  const [unit, setUnit] = useState("");
  const res = useFetch<Readiness>("/readiness/", { org_unit: unit || undefined });
  const d = res.data;
  const nm = (u: { name_en: string; name_so: string }) => (lang === "so" && u.name_so ? u.name_so : u.name_en);
  return (
    <>
      <PageHeader title={t("rd.title")} subtitle={t("rd.subtitle")} actions={<button type="button" className="secondary" onClick={res.reload}>{t("rd.refresh")}</button>} />
      <section className="card"><UnitPicker label={t("rd.pick")} value={unit} onChange={setUnit} /></section>
      <ErrorNotice error={res.error} />
      {res.loading && <Loading variant="table" />}
      {d && (
        <>
          <p className="muted">{nm(d.unit)} · {formatDateTime(d.as_of, lang)} · <Chip tone={d.shift === "day" ? "info" : "warn"}>{t(`rd.shift.${d.shift}` as "rd.shift.day")}</Chip> · {t("rd.hours", { from: d.day_hours[0], to: d.day_hours[1] })}</p>
          {d.totals.serving > 0 && d.totals.on_duty === 0 && <Notice kind="info">{t("rd.noRoster")}</Notice>}
          {d.totals.armed_not_on_duty > 0 && <Notice kind="warn">{t("rd.armedWarn")} ({d.totals.armed_not_on_duty})</Notice>}
          {d.rows.length === 0 ? <EmptyState icon="users" title={t("rd.noRoster")} /> : (
            <section className="card" style={{ overflowX: "auto" }}>
              <table className="table">
                <caption className="sr-only">{t("rd.title")}</caption>
                <thead><tr><th>{t("rd.col.unit")}</th><th>{t("rd.col.serving")}</th><th>{t("rd.col.onDuty")}</th><th>{t("rd.col.armed")}</th>
                  <th>{t("rd.col.unarmed")}</th><th>{t("rd.col.standby")}</th><th>{t("rd.col.off")}</th><th>{t("rd.col.armedOff")}</th></tr></thead>
                <tbody>
                  {d.rows.map((r) => (
                    <tr key={r.unit.id + String(r.directly_in_unit)}>
                      <th scope="row">{r.directly_in_unit ? t("rd.self") : nm(r.unit)}</th>
                      <td>{r.serving}</td><td><strong>{r.on_duty}</strong></td><td>{r.armed_on_duty}</td><td>{r.unarmed_on_duty}</td>
                      <td>{r.standby}</td><td>{r.not_on_shift}</td><td>{r.armed_not_on_duty > 0 ? <Chip tone="bad">{r.armed_not_on_duty}</Chip> : 0}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot><tr><th scope="row">{t("rd.total")}</th><td>{d.totals.serving}</td><td><strong>{d.totals.on_duty}</strong></td><td>{d.totals.armed_on_duty}</td>
                  <td>{d.totals.unarmed_on_duty}</td><td>{d.totals.standby}</td><td>{d.totals.not_on_shift}</td><td>{d.totals.armed_not_on_duty}</td></tr></tfoot>
              </table>
            </section>
          )}
        </>
      )}
    </>
  );
}
