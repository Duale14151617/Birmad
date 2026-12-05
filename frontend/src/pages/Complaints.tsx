import { useState } from "react";
import { api } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { Chip, EmptyState, ErrorNotice, Field, Loading, Notice, PageHeader } from "../components/ui";
import { UnitPicker } from "../components/UnitPicker";
import { useI18n, type Key } from "../i18n";
import { formatDay } from "../lib/format";

interface Row { id: string; unit: { code: string; name_en: string; name_so: string }; received_on: string; channel: string; category: string; outcome: string; closed_on: string | null; status: "open" | "closed"; version: number }
interface Result { results: Row[]; summary: { total: number; open: number; by_category: Record<string, number>; by_outcome: Record<string, number>; median_days_to_close: number | null } }

const CHANNELS = ["in_person", "phone", "letter", "sms", "other"];
const CATEGORIES = ["conduct", "force", "property", "delay", "corruption", "other"];
const OUTCOMES = ["substantiated", "not_substantiated", "resolved", "referred", "withdrawn"];
const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };

/** Public complaints: counts, categories and outcomes only. No name, phone or free text about the public or the member is entered or stored. */
export function Complaints() {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const [openOnly, setOpenOnly] = useState(false);
  const list = useFetch<Result>("/complaints/", openOnly ? { open: 1 } : undefined);
  const [error, setError] = useState<unknown>(null);
  const [pick, setPick] = useState<Record<string, string>>({});
  const manage = can("complaints.manage");
  const s = list.data?.summary;

  async function close(r: Row) {
    setError(null);
    try { await api(`/complaints/${r.id}/close/`, { method: "POST", body: { outcome: pick[r.id], version: r.version } }); list.reload(); } catch (e) { setError(e); }
  }
  return (
    <>
      <PageHeader title={t("cp.title")} subtitle={t("cp.subtitle")} />
      <Notice kind="info">{t("cp.privacy")}</Notice>
      <ErrorNotice error={list.error ?? error} />
      {s && (
        <section className="card" style={{ display: "flex", gap: 24, flexWrap: "wrap" }}>
          <div><strong>{s.total}</strong><br /><span className="muted">{t("cp.total")}</span></div>
          <div><strong>{s.open}</strong><br /><span className="muted">{t("cp.open")}</span></div>
          <div><strong>{s.median_days_to_close ?? "-"}</strong><br /><span className="muted">{t("cp.medianDays")}</span></div>
          {OUTCOMES.map((o) => <div key={o}><strong>{s.by_outcome[o] ?? 0}</strong><br /><span className="muted">{t(`cp.outcome.${o}` as Key)}</span></div>)}
        </section>
      )}
      {manage && <LogForm onDone={list.reload} />}
      <label><input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} /> {t("cp.openOnly")}</label>
      {list.loading && <Loading variant="table" />}
      {list.data && list.data.results.length === 0 && <EmptyState icon="alert" title={t("cp.none")} />}
      {(list.data?.results ?? []).length > 0 && (
        <section className="card" style={{ overflowX: "auto" }}>
          <table className="table">
            <caption className="sr-only">{t("cp.title")}</caption>
            <thead><tr><th>{t("cp.received")}</th><th>{t("cp.unit")}</th><th>{t("cp.category")}</th><th>{t("cp.channel")}</th><th>{t("cp.result")}</th></tr></thead>
            <tbody>
              {list.data!.results.map((r) => (
                <tr key={r.id}>
                  <td>{formatDay(r.received_on, lang)}</td>
                  <td>{lang === "so" && r.unit.name_so ? r.unit.name_so : r.unit.name_en}</td>
                  <td>{t(`cp.cat.${r.category}` as Key)}</td>
                  <td>{t(`cp.ch.${r.channel}` as Key)}</td>
                  <td>
                    {r.status === "closed" ? <Chip tone={r.outcome === "substantiated" ? "warn" : "ok"}>{t(`cp.outcome.${r.outcome}` as Key)}</Chip>
                      : manage ? (
                        <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <select value={pick[r.id] ?? ""} onChange={(e) => setPick({ ...pick, [r.id]: e.target.value })} aria-label={t("cp.result")}>
                            <option value="">-</option>
                            {OUTCOMES.map((o) => <option key={o} value={o}>{t(`cp.outcome.${o}` as Key)}</option>)}
                          </select>
                          <button type="button" className="secondary" disabled={!pick[r.id]} onClick={() => void close(r)}>{t("cp.close")}</button>
                        </span>
                      ) : <Chip tone="warn">{t("cp.open")}</Chip>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}

function LogForm({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  const blank = { org_unit: "", received_on: today(), channel: "in_person", category: "conduct" };
  const [f, setF] = useState(blank);
  const [error, setError] = useState<unknown>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(null);
    try { await api("/complaints/", { method: "POST", body: f }); setF({ ...blank, received_on: today() }); onDone(); } catch (err) { setError(err); }
  }
  return (
    <form className="card" onSubmit={(e) => void submit(e)}>
      <h2 style={{ marginTop: 0 }}>{t("cp.log")}</h2>
      <ErrorNotice error={error} />
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <UnitPicker label={t("cp.unit")} value={f.org_unit} onChange={(id) => setF({ ...f, org_unit: id })} required />
        <Field label={t("cp.received")}><input type="date" value={f.received_on} onChange={(e) => setF({ ...f, received_on: e.target.value })} required /></Field>
        <Field label={t("cp.channel")}><select value={f.channel} onChange={(e) => setF({ ...f, channel: e.target.value })}>{CHANNELS.map((c) => <option key={c} value={c}>{t(`cp.ch.${c}` as Key)}</option>)}</select></Field>
        <Field label={t("cp.category")}><select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{CATEGORIES.map((c) => <option key={c} value={c}>{t(`cp.cat.${c}` as Key)}</option>)}</select></Field>
      </div>
      <button type="submit" disabled={!f.org_unit}>{t("cp.save")}</button>
    </form>
  );
}
