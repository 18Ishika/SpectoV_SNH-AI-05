import { useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { analyze, createClaim } from '../api'
import { makeSampleFiles, SAMPLE_TITLE } from '../sample'
import Analyzing from './Analyzing.jsx'
import { Cross, FileIcon, Upload } from './icons.jsx'

export default function UploadPanel({ onDone }) {
  const [files, setFiles] = useState([])
  const [claimId, setClaimId] = useState('')
  const [title, setTitle] = useState('')
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const input = useRef(null)

  const add = (list) => {
    const ok = [...list].filter((f) => /\.(txt|pdf)$/i.test(f.name))
    setFiles((prev) => {
      const names = new Set(prev.map((f) => f.name))
      return [...prev, ...ok.filter((f) => !names.has(f.name))]
    })
  }

  const loadSample = () => {
    setFiles(makeSampleFiles())
    setTitle(SAMPLE_TITLE)
  }

  const run = async () => {
    setBusy(true)
    setErr('')
    try {
      const created = await createClaim({ claimId: claimId.trim(), title: title.trim(), files })
      await analyze(created.claim_id)
      onDone(created.claim_id)
    } catch (e) {
      setErr(e.message)
      setBusy(false)
    }
  }

  return (
    <div className="wrap narrow">
      <div className="kicker">New audit</div>
      <h1 className="h1">
        Decisions you can <span className="grad">actually trust</span>
      </h1>
      <p className="lead">
        Upload the policy and the claim documents. The AI extracts the evidence, and TrustChain audits it: sources, conflicts, missing
        information, confidence and policy rules. Nothing is taken on faith.
      </p>

      <div
        className={`drop ${over ? 'over' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          add(e.dataTransfer.files)
        }}
        onClick={() => input.current?.click()}
      >
        <input ref={input} type="file" multiple accept=".txt,.pdf" hidden onChange={(e) => add(e.target.files)} />
        <motion.div className="drop-ic" animate={{ y: [0, -6, 0] }} transition={{ repeat: Infinity, duration: 2.6, ease: 'easeInOut' }}>
          <Upload width={26} height={26} />
        </motion.div>
        <b>Drop documents here</b>
        <span>policy, claim form, police report, estimates… (.txt or .pdf)</span>
      </div>

      <AnimatePresence>
        {files.length > 0 && (
          <motion.div className="files" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}>
            {files.map((f) => (
              <motion.span key={f.name} className="fchip" initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} layout>
                <FileIcon width={14} height={14} /> {f.name}
                <button onClick={() => setFiles((p) => p.filter((x) => x !== f))} aria-label={`remove ${f.name}`}>
                  <Cross width={12} height={12} />
                </button>
              </motion.span>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      <div className="row2">
        <label>
          <span>Claim ID (optional)</span>
          <input value={claimId} onChange={(e) => setClaimId(e.target.value)} placeholder="auto: CLM-1001" />
        </label>
        <label>
          <span>Title (optional)</span>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Rear-end collision" />
        </label>
      </div>

      {err && <div className="banner err">{err}</div>}

      <div className="actions">
        <button className="btn primary big" disabled={files.length === 0 || busy} onClick={run}>
          Run audit
        </button>
        <button className="btn ghost" onClick={loadSample} disabled={busy}>
          Load sample claim
        </button>
      </div>

      <AnimatePresence>{busy && <Analyzing />}</AnimatePresence>
    </div>
  )
}
