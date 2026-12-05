import { useState } from "react";
import { api } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { Chip, EmptyState, ErrorNotice, Field, Loading, Notice, PageHeader } from "../components/ui";
import { UnitPicker } from "../components/UnitPicker";
import { useI18n, type Key } from "../i18n";
import { formatDay } from "../lib/format";

interface Counts { enrolled: number; in_training: number; awaiting_posting: number; posted: number; failed: number; withdrawn: number }
interface Unit { id: string; code: string; name_en: string; name_so: string }
interface School { id: string; code: string; name_en: string; name_so: string; active: boolean }
interface IntakeRow {
  id: string; number: number; school: School; holding_unit: Unit; start_date: string; end_date: string | null; note: string;
  version: number; counts: Counts; status: "in_training" | "awaiting_postings" | "posted";
}
interface Member { id: string; personnel: string; full_name: string; service_number: string; status: string; state: string; completed_on: string | null; version: number; current_unit: Unit }
interface Detail extends IntakeRow { members: Member[] }

const STATUS_TONE = { in_training: "info", awaiting_postings: "warn", posted: "ok" } as const;
const STATE_TONE: Record<string, string> = { in_training: "info", awaiting_posting: "warn", posted: "ok", failed: "bad", withdrawn: "neutral" };

/** Parse "name, service number, phone" lines. Blank lines are ignored. */
export function parseMembers(text: string): { full_name: string; service_number: string; phone: string }[] {
  return text.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
    const [name = "", number = "", phone = ""] = l.split(",").map((x) => x.trim());
    return { full_name: name, service_number: number, phone };
  });
}

/** Training intakes: each intake with its school and where its people are now; register a whole intake from a list; close training; see who awaits posting. */
export function Intakes() {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const [open, setOpen] = useState<string | null>(null);
  const list = useFetch<IntakeRow[]>("/training/intakes/");
  const schools = useFetch<School[]>("/training/schools/");
  const sname = (s: School) => (lang === "so" && s.name_so ? s.name_so : s.name_en);

  if (open) return <IntakeDetail id={open} onBack={() => { setOpen(null); list.reload(); }} />;
  return (
    <>
      <PageHeader title={t("intake.title")} subtitle={t("intake.subtitle")} />
      <ErrorNotice error={list.error ?? schools.error} />
      {list.loading && <Loading variant="table" />}
      {list.data && list.data.length === 0 && <EmptyState icon="cap" title={t("intake.none")} hint={t("intake.noneHint")} />}
      {(list.data ?? []).length > 0 && (
        <section className="card" style={{ overflowX: "auto" }}>
          <table className="table">
            <caption className="sr-only">{t("intake.title")}</caption>
            <thead><tr>
              <th>{t("intake.number")}</th><th>{t("intake.school")}</th><th>{t("intake.enrolled")}</th><th>{t("intake.inTraining")}</th>
              <th>{t("intake.completed")}</th><th>{t("intake.posted")}</th><th>{t("intake.status")}</th>
            </tr></thead>
            <tbody>
              {list.data!.map((i) => (
                <tr key={i.id}>
                  <th scope="row"><button type="button" className="link" onClick={() => setOpen(i.id)}>{t("intake.number")} {i.number}</button></th>
                  <td>{sname(i.school)}</td><td>{i.counts.enrolled}</td><td>{i.counts.in_training}</td>
                  <td>{i.counts.awaiting_posting + i.counts.posted}</td><td>{i.counts.posted}</td>
                  <td><Chip tone={STATUS_TONE[i.status]}>{t(`intake.status.${i.status}` as Key)}</Chip></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {can("training.manage") && can("personnel.manage") && <Register schools={(schools.data ?? []).filter((s) => s.active)} onDone={list.reload} />}
      {(schools.data ?? []).length > 0 && (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{t("intake.schools")}</h2>
          <ul className="plain">{schools.data!.map((s) => <li key={s.id}>{sname(s)}</li>)}</ul>
        </section>
      )}
    </>
  );
}

function Register({ schools, onDone }: { schools: School[]; onDone: () => void }) {
  const { t, lang } = useI18n();
  const [f, setF] = useState({ number: "", school: "", holding_unit: "", start_date: "", end_date: "", note: "", members: "" });
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(false);
  const rows = parseMembers(f.members);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(null); setSaved(false);
    try {
      await api("/training/intakes/", { method: "POST", body: { number: Number(f.number), school: f.school, holding_unit: f.holding_unit, start_date: f.start_date, end_date: f.end_date || null, note: f.note, members: rows } });
      setSaved(true); setF({ number: "", school: "", holding_unit: "", start_date: "", end_date: "", note: "", members: "" }); onDone();
    } catch (err) { setError(err); }
  }
  return (
    <form className="card" onSubmit={(e) => void submit(e)}>
      <h2 style={{ marginTop: 0 }}>{t("intake.register")}</h2>
      <p className="muted">{t("intake.registerHint")}</p>
      <ErrorNotice error={error} />
      {saved && <Notice kind="info">{t("intake.saved")}</Notice>}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <Field label={t("intake.number")}><input type="number" min={1} max={999} value={f.number} onChange={(e) => setF({ ...f, number: e.target.value })} required /></Field>
        <Field label={t("intake.school")}>
          <select value={f.school} onChange={(e) => setF({ ...f, school: e.target.value })} required>
            <option value="">{t("intake.pick")}</option>
            {schools.map((s) => <option key={s.id} value={s.id}>{lang === "so" && s.name_so ? s.name_so : s.name_en}</option>)}
          </select>
        </Field>
        <UnitPicker label={t("intake.holdingUnit")} value={f.holding_unit} onChange={(id) => setF({ ...f, holding_unit: id })} required />
        <Field label={t("intake.startDate")}><input type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} required /></Field>
        <Field label={t("intake.endDate")}><input type="date" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field>
      </div>
      <Field label={t("intake.note")}><input value={f.note} maxLength={300} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
      <Field label={t("intake.members")}>
        <textarea rows={8} value={f.members} onChange={(e) => setF({ ...f, members: e.target.value })} required />
      </Field>
      <p className="muted">{t("intake.rows", { n: rows.length })}</p>
      <button type="submit" disabled={!f.number || !f.school || !f.holding_unit || !f.start_date || rows.length === 0}>{t("intake.save")}</button>
    </form>
  );
}

function IntakeDetail({ id, onBack }: { id: string; onBack: () => void }) {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const d = useFetch<Detail>(`/training/intakes/${id}/`);
  const [day, setDay] = useState("");
  const [error, setError] = useState<unknown>(null);
  const manage = can("training.manage");

  async function post(path: string, body: Record<string, unknown>) {
    setError(null);
    try { await api(`/training/intakes/${id}/${path}/`, { method: "POST", body }); d.reload(); } catch (err) { setError(err); }
  }
  const x = d.data;
  return (
    <>
      <PageHeader title={x ? `${t("intake.number")} ${x.number}` : t("intake.title")}
        subtitle={x ? `${lang === "so" && x.school.name_so ? x.school.name_so : x.school.name_en} · ${formatDay(x.start_date, lang)}` : undefined}
        actions={<button type="button" className="secondary" onClick={onBack}>{t("intake.back")}</button>} />
      <ErrorNotice error={d.error ?? error} />
      {d.loading && <Loading variant="table" />}
      {x && (
        <>
          <Notice kind="info">{t("intake.postHint")}</Notice>
          {manage && x.counts.in_training > 0 && (
            <section className="card" style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
              <Field label={t("intake.completedOn")}><input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></Field>
              <button type="button" disabled={!day} onClick={() => void post("complete-all", { completed_on: day })}>{t("intake.completeAll")}</button>
            </section>
          )}
          <section className="card" style={{ overflowX: "auto" }}>
            <table className="table">
              <caption className="sr-only">{t("intake.title")}</caption>
              <thead><tr><th>{t("intake.col.person")}</th><th>{t("intake.col.unit")}</th><th>{t("intake.col.state")}</th>{manage && <th />}</tr></thead>
              <tbody>
                {x.members.map((m) => (
                  <tr key={m.id}>
                    <td><strong>{m.full_name}</strong><br /><span className="muted">{m.service_number}</span></td>
                    <td>{lang === "so" && m.current_unit.name_so ? m.current_unit.name_so : m.current_unit.name_en}</td>
                    <td><Chip tone={STATE_TONE[m.state] ?? "neutral"}>{t(`intake.s.${m.state}` as Key)}</Chip></td>
                    {manage && (
                      <td>
                        {m.status === "in_training" && (
                          <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            <button type="button" className="secondary" disabled={!day} onClick={() => void post("member-status", { member: m.id, status: "completed", completed_on: day, version: m.version })}>{t("intake.markDone")}</button>
                            <button type="button" className="secondary" onClick={() => void post("member-status", { member: m.id, status: "failed", version: m.version })}>{t("intake.markFailed")}</button>
                            <button type="button" className="secondary" onClick={() => void post("member-status", { member: m.id, status: "withdrawn", version: m.version })}>{t("intake.markWithdrawn")}</button>
                          </span>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </>
  );
}
