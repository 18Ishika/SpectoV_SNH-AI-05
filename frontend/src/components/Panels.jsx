import { useState } from 'react'
import { motion } from 'framer-motion'
import { verifyChain } from '../api'
import { pct, pretty } from '../theme'
import { Alert, Check, Cross } from './icons.jsx'

const ROLE_TXT = { winner: 'used', corroborating: 'corroborates', dissenting: 'overruled', reference: 'rulebook', unverified: 'quote not found' }

export function ConfidenceBreakdown({ factors }) {
  const rows = [
    { label: 'Evidence strength', v: factors.strength_of_evidence, kind: 'pos', hint: 'how clearly the evidence leans one way' },
    { label: 'Source trust', v: factors.source_trust, kind: 'pos', hint: 'how reliable the documents used are' },
    { label: 'Conflict penalty', v: factors.conflict_penalty, kind: 'neg', hint: 'documents disagree' },
    { label: 'Missing-info penalty', v: factors.missing_info_penalty, kind: 'neg', hint: 'important info is absent' },
    { label: 'Unverified quotes', v: factors.unverified_share, kind: 'neg', hint: 'AI quotes not found in documents' },
  ]
  return (
    <div className="bars">
      <div className="bars-title">Why this confidence?</div>
      {rows.map((r, i) => (
        <div className="bar" key={r.label} title={r.hint}>
          <div className="bar-top">
            <span>{r.label}</span>
            <b className={r.kind}>{r.kind === 'neg' && r.v > 0 ? '−' : ''}{pct(r.v)}</b>
          </div>
          <div className="bar-track">
            <motion.i
              className={r.kind}
              initial={{ width: 0 }}
              animate={{ width: pct(Math.min(r.v, 1)) }}
              transition={{ duration: 1, delay: 0.3 + i * 0.12, ease: [0.2, 0.8, 0.2, 1] }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}

export function ConflictsPanel({ trace }) {
  const byId = Object.fromEntries(trace.evidence.map((e) => [e.id, e]))
  return (
    <div className="card panel">
      <div className="ptitle"><Alert className="ic red" /> Conflicts <span className="count">{trace.conflicts.length}</span></div>
      {trace.conflicts.length === 0 && <div className="none"><Check className="ic green" /> Documents agree with each other.</div>}
      {trace.conflicts.length > 0 && (
        <div className="items">
          {trace.conflicts.map((c) => {
            const w = byId[c.winner.evidence_id]
            return (
              <div className="conf" key={c.topic}>
                <div className="conf-topic">{pretty(c.topic)}</div>
                <div className="crow win">
                  <Check className="ic green" />
                  <div className="cv"><b>{c.winner.value}</b><span>{c.winner.doc}</span></div>
                  <em>trust {pct(w?.source_trust)}</em>
                </div>
                {c.alternatives.map((a) => (
                  <div className="crow lose" key={a.evidence_id}>
                    <Cross className="ic red" />
                    <div className="cv"><s>{a.value}</s><span>{a.doc}</span></div>
                    <em>trust {pct(byId[a.evidence_id]?.source_trust)}</em>
                  </div>
                ))}
                <div className="cnote">The more trusted source wins, and confidence is reduced.</div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function MissingPanel({ trace }) {
  return (
    <div className="card panel">
      <div className="ptitle"><Alert className="ic amber" /> Missing information <span className="count">{trace.missing.length}</span></div>
      {trace.missing.length === 0 && <div className="none"><Check className="ic green" /> Nothing important is missing.</div>}
      {trace.missing.length > 0 && (
        <div className="items">
          {trace.missing.map((m) => (
            <div className="miss" key={m.info}>
              <b>{m.info}</b>
              {m.why_it_matters && <p>{m.why_it_matters}</p>}
              <span className={`tag ${m.could_change_decision ? 'amber' : ''}`}>{m.could_change_decision ? 'could change the decision' : 'minor'}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function PolicyPanel({ trace }) {
  return (
    <div className="card panel">
      <div className="ptitle"><Check className="ic cyan" /> Policy checks <span className="count">{trace.policies.length}</span></div>
      {trace.policies.length === 0 && <div className="none">No policy clauses were identified.</div>}
      {trace.policies.length > 0 && (
        <div className="items">
          {trace.policies.map((p) => (
            <div className="pol-row" key={p.clause}>
              <div className="pol-head">
                {p.triggered ? <Cross className="ic red" /> : <Check className="ic green" />}
                <b>§{p.clause}</b>
                <span className={`tag ${p.triggered ? 'red' : 'green'}`}>{p.triggered ? `violated → ${p.effect}` : 'complied'}</span>
              </div>
              <p>{p.rule}</p>
              {p.why && <p className="why">{p.why}</p>}
              {p.quote && <blockquote>“{p.quote}”</blockquote>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function EvidenceLog({ trace }) {
  const [open, setOpen] = useState(null)
  return (
    <div className="card">
      <div className="ptitle">Evidence log <span className="count">{trace.evidence.length}</span></div>
      <div className="elog">
        {trace.evidence.map((e) => {
          const role = e.verified ? e.role : 'unverified'
          return (
            <div key={e.id} className={`erow ${role}`} onClick={() => setOpen(open === e.id ? null : e.id)}>
              <span className={`edot ${e.supports.toLowerCase()}`} />
              <span className="etopic">{pretty(e.topic)}</span>
              <span className="evalue">{e.value}</span>
              <span className="edoc">{e.doc}</span>
              <span className="etrust"><i style={{ width: pct(e.source_trust) }} /></span>
              <span className={`tag ${role === 'dissenting' ? 'red' : role === 'unverified' ? 'amber' : role === 'reference' ? 'violet' : ''}`}>{ROLE_TXT[role]}</span>
              {open === e.id && (
                <motion.div className="equote" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }}>
                  “{e.quote}” {e.verified ? <span className="ok"><Check width={12} height={12} /> verified in {e.doc}</span> : <span className="no">not found in document</span>}
                </motion.div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

export function AuditPanel({ latest, onChain }) {
  const [res, setRes] = useState(null)
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const json = JSON.stringify(latest.trace, null, 2)

  const verify = async () => {
    setBusy(true)
    try {
      setRes(await verifyChain())
      onChain?.()
    } finally {
      setBusy(false)
    }
  }
  const download = () => {
    const url = URL.createObjectURL(new Blob([json], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `${latest.trace.claim_id}-audit-trace.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="card audit">
      <div className="ptitle">Audit trail</div>
      <p className="muted">
        Every decision is sealed with a SHA-256 hash that includes the previous record. Change anything after the fact and the chain
        breaks.
      </p>
      <div className="hashbox">
        <span>event hash</span>
        <code>{latest.event_hash}</code>
      </div>
      <div className="actions">
        <button className="btn" onClick={verify} disabled={busy}>{busy ? 'Verifying…' : 'Verify audit chain'}</button>
        <button className="btn ghost" onClick={() => setShow((s) => !s)}>{show ? 'Hide' : 'View'} JSON trace</button>
        <button className="btn ghost" onClick={download}>Download JSON</button>
        {res && (
          <motion.span className={`verdict ${res.ok ? 'ok' : 'no'}`} initial={{ scale: 0.7, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}>
            {res.ok ? <><Check /> Chain intact · {res.checked} events</> : <><Cross /> Broken at event #{res.broken_at_event}</>}
          </motion.span>
        )}
      </div>
      {show && <pre className="json">{json}</pre>}
    </div>
  )
}