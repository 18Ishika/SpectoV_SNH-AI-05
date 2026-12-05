import { motion } from 'framer-motion'
import { DECISION, pct } from '../theme'
import { Logo, Plus } from './icons.jsx'

export default function Sidebar({ claims, selected, onSelect, onNew, chain, onVerify }) {
  return (
    <aside className="side">
      <div className="brand">
        <Logo />
        <div>
          <b>TrustChain</b>
          <small>Self-auditing decisions</small>
        </div>
      </div>

      <button className="btn primary wide" onClick={onNew}>
        <Plus /> New claim
      </button>

      <div className="side-label">Claims</div>
      <div className="clist">
        {claims.length === 0 && <div className="empty-s">No claims yet. Create your first one.</div>}
        {claims.map((c, i) => {
          const d = DECISION[c.decision]
          return (
            <motion.button
              key={c.claim_id}
              className={`citem ${selected === c.claim_id ? 'on' : ''}`}
              style={{ '--c': d ? d.color : '#3a4258' }}
              onClick={() => onSelect(c.claim_id)}
              initial={{ opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.04 }}
            >
              <span className="cbar" />
              <span className="cmain">
                <b>{c.claim_id}</b>
                <small>{c.title || `${c.documents} documents`}</small>
              </span>
              <span className="cdec">
                {d ? (
                  <>
                    <em>{c.decision === 'ESCALATE' ? 'REVIEW' : c.decision}</em>
                    <small>{pct(c.confidence)}</small>
                    {c.outcome && (
                      <small className={c.correct === false ? 'down' : c.correct ? 'up' : ''}>
                        {c.correct === null ? `actual ${c.outcome.toLowerCase()}` : c.correct ? '✓ confirmed' : '✗ wrong'}
                      </small>
                    )}
                  </>
                ) : (
                  <small>pending</small>
                )}
              </span>
            </motion.button>
          )
        })}
      </div>

      <button className={`chain ${chain?.ok === false ? 'bad' : ''}`} onClick={onVerify} title="Click to re-verify the audit chain">
        <span className="pulse" />
        <span>
          <b>{chain == null ? 'Checking chain…' : chain.ok ? 'Audit chain intact' : 'CHAIN BROKEN'}</b>
          <small>
            {chain == null
              ? ' '
              : chain.ok
                ? `${chain.checked} sealed event${chain.checked === 1 ? '' : 's'} verified`
                : `tampering at event #${chain.broken_at_event}`}
          </small>
        </span>
      </button>
    </aside>
  )
}