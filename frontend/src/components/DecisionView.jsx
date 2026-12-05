import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { analyze } from '../api'
import { DECISION } from '../theme'
import Analyzing from './Analyzing.jsx'
import ConfidenceRing from './ConfidenceRing.jsx'
import EvidenceGraph from './EvidenceGraph.jsx'
import { AuditPanel, ConfidenceBreakdown, ConflictsPanel, EvidenceLog, MissingPanel, PolicyPanel } from './Panels.jsx'
import { FeedbackSummary, OutcomePanel } from './Outcome.jsx'

const container = { hidden: {}, show: { transition: { staggerChildren: 0.1 } } }
const item = { hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0, transition: { duration: 0.55, ease: [0.2, 0.8, 0.2, 1] } } }

function narrative(t) {
  const used = t.evidence.filter((e) => e.role !== 'reference').length
  const bad = t.evidence.filter((e) => !e.verified).length
  const nc = t.conflicts.length
  const un = t.conflicts.filter((c) => c.unresolved).length
  const nm = t.missing.length
  const viol = t.policies.filter((p) => p.triggered).length
  const s = [`${used} facts checked across ${t.documents.length} documents.`]
  s.push(bad ? `${bad} AI quote${bad > 1 ? 's' : ''} could not be verified and ${bad > 1 ? 'were' : 'was'} excluded.` : 'Every quote was found verbatim in its source.')
  if (nc) s.push(`${nc} conflict${nc > 1 ? 's' : ''} between documents${un ? `, ${un} unresolved` : ', resolved in favour of the more trusted source'}.`)
  if (nm) s.push(`${nm} piece${nm > 1 ? 's' : ''} of information missing.`)
  s.push(viol ? `${viol} policy clause${viol > 1 ? 's' : ''} violated.` : 'No policy clauses violated.')
  return s.join(' ')
}

export default function DecisionView({ claim, onUpdated, onChain }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const latest = claim.latest

  const run = async () => {
    setBusy(true)
    setErr('')
    try {
      onUpdated(await analyze(claim.claim_id))
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (!latest) {
    return (
      <div className="wrap narrow">
        <div className="kicker">{claim.claim_id}</div>
        <h1 className="h1">Not analysed yet</h1>
        <p className="lead">{claim.documents.length} documents are uploaded. Run the audit to see the decision.</p>
        {err && <div className="banner err">{err}</div>}
        <button className="btn primary big" onClick={run} disabled={busy}>Run audit</button>
        <AnimatePresence>{busy && <Analyzing />}</AnimatePresence>
      </div>
    )
  }

  const t = latest.trace
  const d = DECISION[latest.decision] || DECISION.ESCALATE
  const lean = latest.decision === 'ESCALATE' && t.model_decision !== 'ESCALATE' ? t.model_decision.toLowerCase() : null

  return (
    <motion.div className="wrap" variants={container} initial="hidden" animate="show">
      <motion.div className="topline" variants={item}>
        <div>
          <div className="kicker">Audit report</div>
          <h2 className="h2">{claim.claim_id}{claim.title ? <span> · {claim.title}</span> : null}</h2>
        </div>
        <button className="btn" onClick={run} disabled={busy}>Re-run analysis</button>
      </motion.div>
      {err && <div className="banner err">{err}</div>}

      <motion.section className="card hero" style={{ '--c': d.color }} variants={item}>
        <div className="hero-l">
          <div className="kicker">Decision</div>
          <div className="dword">{d.label}</div>
          <div className="basis">
            <span className="tag">decided by {t.decision_basis}</span>
            {lean && <span className="tag amber">evidence alone leans {lean}</span>}
          </div>
          <p className="narr">{narrative(t)}</p>
        </div>
        <ConfidenceRing value={latest.confidence} color={d.color} />
        <ConfidenceBreakdown factors={t.confidence.factors} />
      </motion.section>

      <motion.div className="sec-title" variants={item}>
        <h3>Evidence graph</h3>
        <span>documents → facts → decision. Thicker green lines carry the most weight; red dashed lines are conflicts.</span>
      </motion.div>
      <motion.div variants={item}>
        <EvidenceGraph trace={t} decision={latest.decision} />
      </motion.div>

      <motion.div className="stack" variants={item}>
        <ConflictsPanel trace={t} />
        <MissingPanel trace={t} />
        <PolicyPanel trace={t} />
      </motion.div>

      <motion.div variants={item}><EvidenceLog trace={t} /></motion.div>

      <motion.div variants={item}>
        <OutcomePanel latest={latest} claimId={claim.claim_id} onUpdated={onUpdated} />
      </motion.div>
      <motion.div variants={item}>
        <FeedbackSummary refreshKey={latest.feedback?.event_hash || 'none'} />
      </motion.div>

      <motion.div variants={item}><AuditPanel latest={latest} onChain={onChain} /></motion.div>

      <AnimatePresence>{busy && <Analyzing title="Re-auditing claim" />}</AnimatePresence>
    </motion.div>
  )
}