import { useMemo, useState } from 'react'
import { Background, Controls, Handle, Position, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { AnimatePresence, motion } from 'framer-motion'
import { DECISION, pct, pretty } from '../theme'
import { Cross } from './icons.jsx'

const ROW = 64
const X = { doc: 0, ev: 215, dec: 480, gap: 740 }
const ROLE_TXT = { winner: 'used', corroborating: 'corroborates', dissenting: 'overruled', reference: 'rulebook', unverified: 'quote not found' }
const GREEN = '#8a9b7e'
const RED = '#b5604f'
const GOLD = '#c8a96a'
const LINE = '#34312c'

/* ---------- custom nodes (short text only; full text is in the detail panel) ---------- */
function DocNode({ data }) {
  return (
    <div className="gn doc" style={{ '--d': `${data.delay}ms` }}>
      <div className="gn-kicker">{pretty(data.kind)}</div>
      <div className="gn-title" title={data.name}>{data.name}</div>
      <div className="meter"><i style={{ width: pct(data.trust) }} /></div>
      <Handle id="r" type="source" position={Position.Right} />
    </div>
  )
}

function EvidenceNode({ data }) {
  const cls = `gn ev ${data.role} ${data.supports.toLowerCase()} ${data.inConflict ? 'inconflict' : ''}`
  return (
    <div className={cls} style={{ '--d': `${data.delay}ms` }}>
      <Handle id="l" type="target" position={Position.Left} />
      <Handle id="t" type="target" position={Position.Top} />
      <div className="gn-kicker"><span className="dot" />{pretty(data.topic)}</div>
      <div className="gn-title" title={data.value}>{data.value}</div>
      <Handle id="r" type="source" position={Position.Right} />
      <Handle id="b" type="source" position={Position.Bottom} />
    </div>
  )
}

function DecisionNode({ data }) {
  return (
    <div className="gn dec" style={{ '--c': data.color, '--d': `${data.delay}ms` }}>
      <Handle id="l" type="target" position={Position.Left} />
      <Handle id="t" type="target" position={Position.Top} />
      <Handle id="rt" type="target" position={Position.Right} />
      <div className="gn-kicker">decision</div>
      <div className="dec-word">{data.label}</div>
      <div className="dec-conf">{pct(data.confidence)}</div>
    </div>
  )
}

function PolicyNode({ data }) {
  const bad = data.violated > 0
  return (
    <div className={`gn pol ${bad ? 'bad' : ''}`} style={{ '--d': `${data.delay}ms` }}>
      <div className="gn-kicker">policy</div>
      <div className="gn-title">{bad ? `${data.violated} violated` : 'All clear'}</div>
      <div className="gn-sub">{data.total} clauses checked</div>
      <Handle id="b" type="source" position={Position.Bottom} />
    </div>
  )
}

function GapNode({ data }) {
  return (
    <div className="gn gap" style={{ '--d': `${data.delay}ms` }}>
      <div className="gn-kicker">{data.flip ? 'missing · could flip' : 'missing'}</div>
      <div className="gn-title small" title={data.info}>{data.info}</div>
      <Handle id="ls" type="source" position={Position.Left} />
    </div>
  )
}

const nodeTypes = { doc: DocNode, ev: EvidenceNode, dec: DecisionNode, pol: PolicyNode, gap: GapNode }

const edgeBase = { type: 'smoothstep', pathOptions: { borderRadius: 10 } }

/* ---------- turn the trace into nodes + edges ---------- */
function buildFlow(t, decision) {
  const d = DECISION[decision] || DECISION.ESCALATE
  const details = {}
  const conflictTopics = new Set(t.conflicts.map((c) => c.topic))

  // vertical order: each conflict group together (winner first), then the rest grouped by document
  const pos = {}
  let y = 0
  const inGroup = new Set()
  t.conflicts.forEach((c) => {
    const ids = [c.winner.evidence_id, ...c.alternatives.map((a) => a.evidence_id)]
    ids.forEach((id) => {
      pos[id] = y
      inGroup.add(id)
      y += ROW + 18
    })
    y += 4
  })
  const docOrder = t.documents.map((x) => x.name)
  const rest = t.evidence
    .filter((e) => !inGroup.has(e.id))
    .sort((a, b) => (a.role === 'reference') - (b.role === 'reference') || docOrder.indexOf(a.doc) - docOrder.indexOf(b.doc))
  rest.forEach((e) => {
    pos[e.id] = y
    y += ROW
  })
  const H = Math.max(y - ROW, 0)
  const decY = H / 2 - 40

  const nodes = []
  const edges = []

  // documents
  const byDoc = {}
  t.evidence.forEach((e) => (byDoc[e.doc] ||= []).push(e))
  let docs = t.documents.map((dc) => {
    const evs = byDoc[dc.name] || []
    const mean = evs.length ? evs.reduce((s, e) => s + pos[e.id], 0) / evs.length : 0
    const trust = evs.length ? evs[0].source_trust : 0.5
    return { ...dc, y: mean, trust }
  })
  docs.sort((a, b) => a.y - b.y)
  docs.forEach((dc, i) => {
    if (i > 0 && dc.y < docs[i - 1].y + 84) dc.y = docs[i - 1].y + 84
  })
  docs.forEach((dc, i) => {
    const id = `doc:${dc.name}`
    nodes.push({ id, type: 'doc', position: { x: X.doc, y: dc.y }, data: { name: dc.name, kind: dc.kind, trust: dc.trust, delay: i * 70 } })
    details[id] = {
      title: dc.name,
      sub: pretty(dc.kind),
      rows: [['Document type', pretty(dc.kind)], ['Source trust', pct(dc.trust)], ['Facts extracted', String((byDoc[dc.name] || []).length)]],
    }
  })

  // evidence
  t.evidence.forEach((e, i) => {
    const role = e.verified ? e.role : 'unverified'
    nodes.push({
      id: e.id,
      type: 'ev',
      position: { x: X.ev, y: pos[e.id] },
      data: { topic: e.topic, value: e.value, doc: e.doc, role, supports: e.supports, inConflict: conflictTopics.has(e.topic) && e.role === 'winner', delay: 250 + i * 50 },
    })
    details[e.id] = {
      title: pretty(e.topic),
      value: e.value,
      sub: `${e.doc} · ${ROLE_TXT[role]}`,
      rows: [
        ['Source', e.doc],
        ['Source trust', pct(e.source_trust)],
        ['Weight in decision', e.weight ? e.weight.toFixed(2) : '0 (not scored)'],
        ['Points toward', e.supports === 'NEUTRAL' ? 'neutral' : e.supports.toLowerCase()],
        ['Contribution', e.contribution != null ? `${Math.round(e.contribution * 100)}% of the score` : 'none'],
        ['Quote verified', e.verified ? 'found verbatim in document' : 'NOT FOUND, excluded'],
      ],
      quote: e.quote,
      bad: !e.verified,
    }
    edges.push({ ...edgeBase, id: `d-${e.id}`, source: `doc:${e.doc}`, sourceHandle: 'r', target: e.id, targetHandle: 'l', style: { stroke: LINE, strokeWidth: 1 } })
  })

  // decision
  nodes.push({ id: 'decision', type: 'dec', position: { x: X.dec, y: decY }, data: { label: d.label, color: d.color, confidence: t.confidence.final, delay: 700 } })
  details.decision = {
    title: d.label,
    sub: 'final decision',
    rows: [
      ['Confidence', pct(t.confidence.final)],
      ['Decided by', t.decision_basis],
      ['Evidence score', `${t.score >= 0 ? '+' : ''}${t.score.toFixed(2)} (−1 deny … +1 approve)`],
      ['Predicted outcome', t.predicted_outcome || 'none (needs a human)'],
    ],
  }

  // supports / opposes: plain lines, no arrowheads, weight shown by thickness
  ;(t.graph?.edges || []).forEach((e, i) => {
    if (e.rel !== 'SUPPORTS' && e.rel !== 'OPPOSES') return
    const c = e.rel === 'SUPPORTS' ? GREEN : RED
    edges.push({
      ...edgeBase,
      id: `s-${i}`, source: e.source, sourceHandle: 'r', target: 'decision', targetHandle: 'l',
      style: { stroke: c, strokeWidth: Math.min(1.2 + (e.weight || 0) * 4, 3.5), opacity: 0.85 },
    })
  })

  // conflicts (winner above, overruled below)
  t.conflicts.forEach((c, i) =>
    c.alternatives.forEach((a, j) =>
      edges.push({
        ...edgeBase,
        id: `c-${i}-${j}`, source: c.winner.evidence_id, sourceHandle: 'b', target: a.evidence_id, targetHandle: 't',
        label: 'conflict', labelStyle: { fill: RED, fontSize: 10.5, fontWeight: 600, letterSpacing: '.06em' }, labelBgStyle: { fill: '#0f0e0d' }, labelBgPadding: [6, 3],
        style: { stroke: RED, strokeWidth: 1.2, strokeDasharray: '4 4' },
      }),
    ),
  )

  // policy summary
  if (t.policies.length) {
    const violated = t.policies.filter((p) => p.triggered).length
    nodes.push({ id: 'policy', type: 'pol', position: { x: X.dec, y: decY - 120 }, data: { violated, total: t.policies.length, delay: 600 } })
    details.policy = {
      title: 'Policy checks',
      sub: `${t.policies.length} clauses from the policy`,
      rows: t.policies.map((p) => [`§${p.clause}`, p.triggered ? `VIOLATED → ${p.effect}` : 'complied']),
    }
    edges.push({ ...edgeBase, id: 'p-d', source: 'policy', sourceHandle: 'b', target: 'decision', targetHandle: 't', style: { stroke: violated ? RED : LINE, strokeWidth: 1.2 } })
  }

  // gaps
  const n = t.missing.length
  t.missing.forEach((m, i) => {
    const id = `gap${i}`
    nodes.push({ id, type: 'gap', position: { x: X.gap, y: decY + 20 - ((n - 1) * 84) / 2 + i * 84 }, data: { info: m.info, flip: m.could_change_decision, delay: 800 + i * 70 } })
    details[id] = {
      title: 'Missing information',
      value: m.info,
      sub: m.could_change_decision ? 'could change the decision' : 'unlikely to change the decision',
      rows: [['Why it matters', m.why_it_matters || '—']],
    }
    edges.push({ ...edgeBase, id: `g-${i}`, source: id, sourceHandle: 'ls', target: 'decision', targetHandle: 'rt', style: { stroke: GOLD, strokeWidth: 1.2, strokeDasharray: '4 4', opacity: 0.8 } })
  })

  return { nodes, edges, details }
}

export default function EvidenceGraph({ trace, decision }) {
  const { nodes, edges, details } = useMemo(() => buildFlow(trace, decision), [trace, decision])
  const [sel, setSel] = useState(null)
  const detail = sel ? details[sel] : null

  return (
    <div className="card graph">
      <div className="ghint">Click any node to inspect it</div>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.04 }}
        minZoom={0.3}
        maxZoom={1.6}
        nodesConnectable={false}
        zoomOnScroll={false}
        preventScrolling={false}
        proOptions={{ hideAttribution: true }}
        onNodeClick={(_, n) => setSel(n.id)}
        onPaneClick={() => setSel(null)}
      >
        <Background gap={28} size={1} color="#1a1917" />
        <Controls showInteractive={false} />
      </ReactFlow>

      <div className="legend">
        <span><i style={{ background: GREEN }} />supports</span>
        <span><i style={{ background: RED }} />opposes / conflict</span>
        <span><i style={{ background: GOLD }} />missing info</span>
      </div>

      <AnimatePresence>
        {detail && (
          <motion.div className="gdetail" key={sel} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 16 }} transition={{ duration: 0.2 }}>
            <button className="gclose" onClick={() => setSel(null)} aria-label="close"><Cross width={14} height={14} /></button>
            <div className="gd-sub">{detail.sub}</div>
            <div className="gd-title">{detail.title}</div>
            {detail.value && <div className="gd-value">{detail.value}</div>}
            <dl>
              {detail.rows.map(([k, v]) => (
                <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
              ))}
            </dl>
            {detail.quote && <blockquote className={detail.bad ? 'bad' : ''}>“{detail.quote}”</blockquote>}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}