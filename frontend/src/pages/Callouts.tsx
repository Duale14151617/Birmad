import { useState } from "react";
import { api } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { Chip, EmptyState, ErrorNotice, Field, Loading, PageHeader } from "../components/ui";
import { UnitPicker } from "../components/UnitPicker";
import { useI18n } from "../i18n";
import { formatDateTime } from "../lib/format";

interface CallOut {
  id: string; unit: { code: string; name_en: string; name_so: string }; reference: string; category: string; location: string; summary: string;
  received_at: string; responded_at: string | null; arrived_at: string | null; closed_at: string | null; members_sent: number | null; outcome: string;
  by_sms: boolean; version: number; minutes_to_respond: number | null; minutes_to_arrive: number | null;
}
interface Result { results: CallOut[]; summary: { total: number; open: number; median_minutes_to_respond: number | null; median_minutes_to_arrive: number | null } }

const localNow = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
const dash = (n: number | null) => (n === null ? "-" : String(n));

/** The call-out log: each dispatch of a unit to an incident, with the response times between the steps. */
export function Callouts() {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const [openOnly, setOpenOnly] = useState(false);
  const list = useFetch<Result>("/callouts/", openOnly ? { open: 1 } : undefined);
  const [error, setError] = useState<unknown>(null);
  const manage = can("callouts.manage");

  async function step(c: CallOut, body: Record<string, unknown>) {
    setError(null);
    try { await api(`/callouts/${c.id}/times/`, { method: "POST", body: { ...body, version: c.version } }); list.reload(); } catch (e) { setError(e); }
  }
  const s = list.data?.summary;
  return (
    <>
      <PageHeader title={t("co.title")} subtitle={t("co.subtitle")} />
      <ErrorNotice error={list.error ?? error} />
      {s && (
        <section className="card" style={{ display: "flex", gap: 24, flexWrap: "wrap" }}>
          <div><strong>{s.total}</strong><br /><span className="muted">{t("co.total")}</span></div>
          <div><strong>{s.open}</strong><br /><span className="muted">{t("co.status.open")}</span></div>
          <div><strong>{dash(s.median_minutes_to_respond)}</strong><br /><span className="muted">{t("co.medianRespond")}</span></div>
          <div><strong>{dash(s.median_minutes_to_arrive)}</strong><br /><span className="muted">{t("co.medianArrive")}</span></div>
        </section>
      )}
      {manage && <LogForm onDone={list.reload} />}
      {manage && <DispatchNumbers />}
      <label><input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} /> {t("co.openOnly")}</label>
      {list.loading && <Loading variant="table" />}
      {list.data && list.data.results.length === 0 && <EmptyState icon="alert" title={t("co.none")} />}
      {(list.data?.results ?? []).length > 0 && (
        <section className="card" style={{ overflowX: "auto" }}>
          <table className="table">
            <caption className="sr-only">{t("co.title")}</caption>
            <thead><tr><th>{t("co.received")}</th><th>{t("co.reference")}</th><th>{t("co.unit")}</th><th>{t("co.location")}</th>
              <th>{t("co.toRespond")}</th><th>{t("co.toArrive")}</th><th /></tr></thead>
            <tbody>
              {list.data!.results.map((c) => (
                <tr key={c.id}>
                  <td>{formatDateTime(c.received_at, lang)}</td>
                  <td>{c.reference}<br /><span className="muted">{c.category}</span>{c.by_sms && <> <Chip tone="ok">SMS</Chip></>}</td>
                  <td>{lang === "so" && c.unit.name_so ? c.unit.name_so : c.unit.name_en}</td>
                  <td>{c.location}</td>
                  <td>{dash(c.minutes_to_respond)}</td><td>{dash(c.minutes_to_arrive)}</td>
                  <td>
                    {c.closed_at ? <Chip tone="ok">{t("co.status.closed")}</Chip> : manage ? (
                      <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {!c.responded_at && <button type="button" className="secondary" onClick={() => void step(c, { responded_at: new Date().toISOString() })}>{t("co.moved")}</button>}
                        {c.responded_at && !c.arrived_at && <button type="button" className="secondary" onClick={() => void step(c, { arrived_at: new Date().toISOString() })}>{t("co.arrived")}</button>}
                        {c.arrived_at && <button type="button" className="secondary" onClick={() => void step(c, { closed_at: new Date().toISOString(), outcome: window.prompt(t("co.outcome")) ?? "" })}>{t("co.closed")}</button>}
                      </span>
                    ) : <Chip tone="warn">{t("co.status.open")}</Chip>}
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
  const blank = { org_unit: "", reference: "", category: "", location: "", summary: "", received_at: localNow(), members_sent: "" };
  const [f, setF] = useState(blank);
  const [error, setError] = useState<unknown>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(null);
    try {
      await api("/callouts/", { method: "POST", body: { ...f, received_at: new Date(f.received_at).toISOString(), members_sent: f.members_sent === "" ? null : Number(f.members_sent) } });
      setF({ ...blank, received_at: localNow() }); onDone();
    } catch (err) { setError(err); }
  }
  return (
    <form className="card" onSubmit={(e) => void submit(e)}>
      <h2 style={{ marginTop: 0 }}>{t("co.log")}</h2>
      <ErrorNotice error={error} />
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <UnitPicker label={t("co.unit")} value={f.org_unit} onChange={(id) => setF({ ...f, org_unit: id })} required />
        <Field label={t("co.received")}><input type="datetime-local" value={f.received_at} onChange={(e) => setF({ ...f, received_at: e.target.value })} required /></Field>
        <Field label={t("co.reference")}><input value={f.reference} maxLength={40} onChange={(e) => setF({ ...f, reference: e.target.value })} /></Field>
        <Field label={t("co.category")}><input value={f.category} maxLength={60} onChange={(e) => setF({ ...f, category: e.target.value })} /></Field>
        <Field label={t("co.location")}><input value={f.location} maxLength={200} onChange={(e) => setF({ ...f, location: e.target.value })} /></Field>
        <Field label={t("co.sent")}><input type="number" min={0} max={500} value={f.members_sent} onChange={(e) => setF({ ...f, members_sent: e.target.value })} /></Field>
      </div>
      <Field label={t("co.summary")}><input value={f.summary} maxLength={500} onChange={(e) => setF({ ...f, summary: e.target.value })} /></Field>
      <button type="submit" disabled={!f.org_unit}>{t("co.save")}</button>
    </form>
  );
}

interface Dispatcher { id: string; phone: string; label: string; active: boolean; version: number }

/** Numbers allowed to log call-outs by SMS (the 911 dispatch centre). Only the last four digits are shown. Shown to those who may manage them. */
function DispatchNumbers() {
  const { t } = useI18n();
  const list = useFetch<{ results: Dispatcher[] }>("/callouts/senders/");
  const [f, setF] = useState({ phone: "", label: "" });
  const [error, setError] = useState<unknown>(null);
  if (list.error) return null; // not allowed to manage the dispatch numbers: show nothing
  async function add(e: React.FormEvent) {
    e.preventDefault(); setError(null);
    try { await api("/callouts/senders/add/", { method: "POST", body: f }); setF({ phone: "", label: "" }); list.reload(); } catch (err) { setError(err); }
  }
  async function off(d: Dispatcher) {
    setError(null);
    try { await api(`/callouts/${d.id}/senders/off/`, { method: "POST", body: { version: d.version } }); list.reload(); } catch (err) { setError(err); }
  }
  return (
    <section className="card">
      <h2 style={{ marginTop: 0 }}>{t("co.dispatch")}</h2>
      <p className="muted">{t("co.dispatchNote")}</p>
      <ErrorNotice error={error} />
      {(list.data?.results ?? []).map((d) => (
        <p key={d.id}>{d.label || "-"} · {d.phone} {d.active ? <button type="button" className="secondary" onClick={() => void off(d)}>{t("co.switchOff")}</button> : <Chip tone="warn">{t("co.off")}</Chip>}</p>
      ))}
      <form onSubmit={(e) => void add(e)} style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <Field label={t("co.phone")}><input value={f.phone} inputMode="tel" onChange={(e) => setF({ ...f, phone: e.target.value })} required /></Field>
        <Field label={t("co.label")}><input value={f.label} maxLength={100} onChange={(e) => setF({ ...f, label: e.target.value })} /></Field>
        <button type="submit">{t("co.addDispatcher")}</button>
      </form>
    </section>
  );
}
