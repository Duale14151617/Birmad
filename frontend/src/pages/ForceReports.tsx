import { useState } from "react";
import { api } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { Chip, EmptyState, ErrorNotice, Field, Loading, PageHeader } from "../components/ui";
import { useI18n, type Key } from "../i18n";
import { formatDateTime } from "../lib/format";

interface Report {
  id: string; kind: string; occurred_at: string; rounds_fired: number | null; unit: { code: string; name_en: string; name_so: string };
  member: { id: string; name: string; service_number: string | null }; callout: { id: string; reference: string } | null; weapon: { id: string; identifier: string } | null;
  injury_member: boolean; injury_other: boolean; fatality: boolean; statement: string; created_by: string; status: "submitted" | "reviewed";
  outcome: string; review_note: string; reviewed_by: string; version: number;
}
interface Person { id: string; full_name: string; service_number: string | null }
interface Page<T> { results: T[] }

const KINDS = ["discharge_operational", "discharge_warning", "discharge_accidental", "force_physical", "force_other"] as const;
const localNow = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };

/** Use-of-force and weapon-discharge reports: one short report each time, about one member, linked to the call-out, reviewed once by someone independent. */
export function ForceReports() {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const [pending, setPending] = useState(false);
  const list = useFetch<Page<Report>>("/force-reports/", pending ? { pending: 1 } : undefined);
  const [error, setError] = useState<unknown>(null);

  async function review(r: Report, outcome: "within_policy" | "referred") {
    setError(null);
    const note = outcome === "referred" ? (window.prompt(t("fr.referNote")) ?? "") : (window.prompt(t("fr.noteOptional")) ?? "");
    if (outcome === "referred" && !note.trim()) return;
    try { await api(`/force-reports/${r.id}/review/`, { method: "POST", body: { outcome, note, version: r.version } }); list.reload(); } catch (e) { setError(e); }
  }
  return (
    <>
      <PageHeader title={t("fr.title")} subtitle={t("fr.subtitle")} />
      <ErrorNotice error={list.error ?? error} />
      {can("force.report") && <NewReport onDone={list.reload} />}
      <label><input type="checkbox" checked={pending} onChange={(e) => setPending(e.target.checked)} /> {t("fr.pendingOnly")}</label>
      {list.loading && <Loading variant="table" />}
      {list.data && list.data.results.length === 0 && <EmptyState icon="alert" title={t("fr.none")} />}
      {(list.data?.results ?? []).length > 0 && (
        <section className="card" style={{ overflowX: "auto" }}>
          <table className="table">
            <caption className="sr-only">{t("fr.title")}</caption>
            <thead><tr><th>{t("fr.when")}</th><th>{t("fr.member")}</th><th>{t("fr.kind")}</th><th>{t("fr.link")}</th><th>{t("fr.statement")}</th><th>{t("fr.status")}</th></tr></thead>
            <tbody>
              {list.data!.results.map((r) => (
                <tr key={r.id}>
                  <td>{formatDateTime(r.occurred_at, lang)}</td>
                  <td>{r.member.name}<br /><span className="muted">{r.member.service_number ?? ""} · {lang === "so" && r.unit.name_so ? r.unit.name_so : r.unit.name_en}</span></td>
                  <td>{t(`fr.kind.${r.kind}` as Key)}{r.rounds_fired ? ` (${r.rounds_fired})` : ""}
                    {(r.injury_member || r.injury_other || r.fatality) && <><br />{r.fatality && <Chip tone="bad">{t("fr.fatality")}</Chip>} {(r.injury_member || r.injury_other) && <Chip tone="warn">{t("fr.injury")}</Chip>}</>}</td>
                  <td>{r.callout?.reference ?? "-"}{r.weapon ? <><br /><span className="muted">{r.weapon.identifier}</span></> : null}</td>
                  <td style={{ maxWidth: 320 }}>{r.statement}<br /><span className="muted">{r.created_by}</span></td>
                  <td>
                    {r.status === "reviewed"
                      ? <><Chip tone={r.outcome === "referred" ? "warn" : "ok"}>{t(`fr.outcome.${r.outcome}` as Key)}</Chip><br /><span className="muted">{r.reviewed_by}{r.review_note ? `: ${r.review_note}` : ""}</span></>
                      : can("force.review")
                        ? <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            <button type="button" className="secondary" onClick={() => void review(r, "within_policy")}>{t("fr.outcome.within_policy")}</button>
                            <button type="button" className="secondary" onClick={() => void review(r, "referred")}>{t("fr.outcome.referred")}</button>
                          </span>
                        : <Chip tone="warn">{t("fr.awaiting")}</Chip>}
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

function NewReport({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  const blank = { kind: "discharge_operational", occurred_at: localNow(), rounds_fired: "", statement: "", callout: "", injury_member: false, injury_other: false, fatality: false };
  const [f, setF] = useState(blank);
  const [term, setTerm] = useState("");
  const [people, setPeople] = useState<Person[]>([]);
  const [member, setMember] = useState<Person | null>(null);
  const [error, setError] = useState<unknown>(null);
  const callouts = useFetch<{ results: { id: string; reference: string; category: string }[] }>("/callouts/");

  async function find() {
    setError(null);
    try { setPeople((await api<Page<Person>>("/personnel/", { query: { q: term, page_size: 8 } })).results); } catch (e) { setError(e); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(null);
    try {
      await api("/force-reports/", { method: "POST", body: { ...f, personnel: member!.id, callout: f.callout || null, occurred_at: new Date(f.occurred_at).toISOString(), rounds_fired: f.rounds_fired === "" ? null : Number(f.rounds_fired) } });
      setF({ ...blank, occurred_at: localNow() }); setMember(null); setPeople([]); setTerm(""); onDone();
    } catch (err) { setError(err); }
  }
  const discharge = f.kind.startsWith("discharge");
  return (
    <form className="card" onSubmit={(e) => void submit(e)}>
      <h2 style={{ marginTop: 0 }}>{t("fr.new")}</h2>
      <ErrorNotice error={error} />
      <Field label={t("fr.member")}>
        {member ? <span>{member.full_name} ({member.service_number ?? "-"}) <button type="button" className="secondary" onClick={() => setMember(null)}>{t("fr.change")}</button></span> : (
          <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <input value={term} placeholder={t("fr.findMember")} onChange={(e) => setTerm(e.target.value)} />
            <button type="button" className="secondary" disabled={term.trim().length < 2} onClick={() => void find()}>{t("fr.find")}</button>
            {people.map((p) => <button key={p.id} type="button" className="secondary" onClick={() => setMember(p)}>{p.full_name} {p.service_number ?? ""}</button>)}
          </span>)}
      </Field>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
        <Field label={t("fr.kind")}>
          <select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value, rounds_fired: e.target.value.startsWith("discharge") ? f.rounds_fired : "" })}>
            {KINDS.map((k) => <option key={k} value={k}>{t(`fr.kind.${k}` as Key)}</option>)}
          </select>
        </Field>
        <Field label={t("fr.when")}><input type="datetime-local" value={f.occurred_at} onChange={(e) => setF({ ...f, occurred_at: e.target.value })} required /></Field>
        {discharge && <Field label={t("fr.rounds")}><input type="number" min={1} max={500} value={f.rounds_fired} onChange={(e) => setF({ ...f, rounds_fired: e.target.value })} required /></Field>}
        <Field label={t("fr.callout")}>
          <select value={f.callout} onChange={(e) => setF({ ...f, callout: e.target.value })}>
            <option value="">-</option>
            {(callouts.data?.results ?? []).map((c) => <option key={c.id} value={c.id}>{c.reference} {c.category}</option>)}
          </select>
        </Field>
      </div>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <label><input type="checkbox" checked={f.injury_member} onChange={(e) => setF({ ...f, injury_member: e.target.checked })} /> {t("fr.injuryMember")}</label>
        <label><input type="checkbox" checked={f.injury_other} onChange={(e) => setF({ ...f, injury_other: e.target.checked })} /> {t("fr.injuryOther")}</label>
        <label><input type="checkbox" checked={f.fatality} onChange={(e) => setF({ ...f, fatality: e.target.checked })} /> {t("fr.fatality")}</label>
      </div>
      <Field label={t("fr.statement")}><textarea value={f.statement} maxLength={1000} rows={3} onChange={(e) => setF({ ...f, statement: e.target.value })} required /></Field>
      <button type="submit" disabled={!member || !f.statement.trim()}>{t("fr.save")}</button>
    </form>
  );
}
