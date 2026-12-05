import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { getFeedback, recordOutcome } from '../api'
import { pct, pretty } from '../theme'

const CAUSE_TXT = {
  source_over_weighted: 'Source over-weighted',
  right_evidence_overruled: 'Correct evidence was overruled',
  policy_or_extraction_error: 'Policy / extraction error',
  missing_info: 'Missing information',
  extraction_error: 'Extraction error',
  no_clear_cause: 'No clear cause',
}

function verdict(f) {
  if (f.correct === null) return { txt: 'Escalated: no call to grade', cls: 'neutral' }
  return f.correct ? { txt: 'Engine was correct', cls: 'ok' } : { txt: 'Engine was wrong', cls: 'wrong' }
}

/* ---------- per-claim: form, then predicted vs actual + attribution + trust ---------- */
export function OutcomePanel({ latest, claimId, onUpdated }) {
  const [actual, setActual] = useState('INVALID')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const f = latest.feedback

  const save = async () => {
    setBusy(true)
    setErr('')
    try {
      onUpdated(await recordOutcome(claimId, actual, note.trim()))
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (!f) {
    return (
      <section className="card oc">
        <div className="kicker">Outcome tracking</div>
        <p className="oc-lead">
          The engine said <b>{latest.decision === 'ESCALATE' ? 'MANUAL REVIEW' : latest.decision}</b> at {pct(latest.confidence)}. What actually happened?
        </p>
        <div className="oc-seg">
          <button className={actual === 'VALID' ? 'on' : ''} onClick={() => setActual('VALID')}>Valid · legitimate, paid correctly</button>
          <button className={actual === 'INVALID' ? 'on' : ''} onClick={() => setActual('INVALID')}>Invalid · fraud / not payable</button>
        </div>
        <input className="oc-note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note, e.g. fraud confirmed by SIU" />
        {err && <div className="banner err">{err}</div>}
        <button className="btn primary" onClick={save} disabled={busy}>{busy ? 'Saving…' : 'Record outcome'}</button>
      </section>
    )
  }

  const v = verdict(f)
  return (
    <motion.section className="card oc" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <div className="kicker">Outcome tracking</div>

      <div className="oc-cmp">
        <div><small>Predicted</small><b>{f.predicted ?? 'Manual review'}</b><em>{pct(latest.confidence)} confidence</em></div>
        <span className="oc-arrow">→</span>
        <div><small>Actual</small><b>{f.actual}</b><em>{f.note || 'no note'}</em></div>
        <span className={`oc-verdict ${v.cls}`}>{v.txt}</span>
      </div>

      {f.causes.length > 0 && (
        <>
          <div className="oc-h">Why it went wrong</div>
          <ul className="oc-list">
            {f.causes.map((c, i) => (
              <li key={i}><b>{CAUSE_TXT[c.cause] || pretty(c.cause)}</b><span>{c.detail}</span></li>
            ))}
          </ul>
        </>
      )}

      {f.trust_updates.length > 0 && (
        <>
          <div className="oc-h">Source trust updated</div>
          <ul className="oc-list">
            {f.trust_updates.map((u, i) => (
              <li key={i} className="oc-trust">
                <b>{pretty(u.kind)}</b>
                <span>
                  {typeof u.right === 'number' ? `${u.right} right · ${u.wrong} wrong` : u.right ? '✓ right' : '✗ wrong'}
                  {' · '}{pct(u.trust_before)} → {pct(u.trust_after)}
                </span>
                {(u.items || []).map((it) => (
                  <div key={it.evidence_id} className="oc-item">
                    <i className={it.right ? 'up' : 'down'}>{it.right ? '✓' : '✗'}</i>{' '}
                    {it.doc}{it.speaker ? ` (${it.speaker})` : ''}: {pretty(it.topic)} = {it.value}, pointed {it.supports.toLowerCase()}
                  </div>
                ))}
              </li>
            ))}
          </ul>
        </>
      )}

      <div className="oc-hash">sealed in audit chain · {f.event_hash.slice(0, 16)}…</div>
    </motion.section>
  )
}

/* ---------- global: accuracy, learned trust, calibration, recent ---------- */
export function FeedbackSummary({ refreshKey }) {
  const [s, setS] = useState(null)
  useEffect(() => {
    getFeedback().then(setS).catch(() => {})
  }, [refreshKey])
  if (!s || s.total_outcomes === 0) return null

  return (
    <section className="card oc">
      <div className="kicker">Feedback loop</div>
      <div className="oc-stats">
        <div><small>Outcomes</small><b>{s.total_outcomes}</b></div>
        <div><small>Accuracy</small><b>{s.accuracy == null ? 'n/a' : pct(s.accuracy)}</b></div>
      </div>

      <div className="oc-h">Learned source trust</div>
      {Object.entries(s.trust).map(([k, v]) => (
        <div className="oc-bar" key={k}>
          <span>{pretty(k)}</span>
          <div className="meter"><i style={{ width: pct(v) }} /></div>
          <em>{pct(v)}</em>
        </div>
      ))}

      <div className="oc-h">Calibration · confidence bin → hit rate</div>
      <div className="oc-chips">
        {s.calibration.length === 0 && <span>no graded decisions yet</span>}
        {s.calibration.map((c) => (
          <span key={c.bin}>{c.bin * 10}–{c.bin * 10 + 10}%: {c.correct}/{c.n}</span>
        ))}
      </div>

      <div className="oc-h">Recent</div>
      <ul className="oc-list">
        {s.recent.map((r) => (
          <li key={r.claim_id}>
            <b>{r.claim_id}</b>
            <span>
              {r.predicted ?? 'manual review'} → {r.actual}{' '}
              <i className={r.correct === null ? '' : r.correct ? 'up' : 'down'}>{r.correct === null ? '' : r.correct ? '✓' : '✗'}</i>
              {r.causes.length > 0 && ` · ${r.causes.map((c) => CAUSE_TXT[c.cause] || c.cause).join(', ')}`}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}