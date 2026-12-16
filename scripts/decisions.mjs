// Reconstruct the inputs used by Mist's DecisionDatasetLoader at fcbb01f2.
// Run with the pinned public hard.jsonl and a local Mist server.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

const file = readFileSync(process.argv[2], 'utf8')
const sha256 = (value) => createHash('sha256').update(value).digest('hex')
assert.equal(sha256(file), '89e9e6becb33ed88c1de7d42dcc87531b2fb64cfaef4e1986faf7c37b3f80ebb')
const inputs = file
  .trim()
  .split('\n')
  .map((line) => {
    const { labels, state, question } = JSON.parse(line)
    const { instructions, criteria, type } = question
    const options = labels.map((value, i) => {
      const label = String(value)
      const key = type === 'noul' ? ({ yes: 'true', no: 'false' }[label] ?? label) : label
      const description = criteria[Array.isArray(criteria) ? i : key]
      return description && description !== label ? `${label}: ${description}` : label
    })
    return {
      model: 'qwen4-35b-a3b',
      mode: 'balanced',
      state: typeof state === 'string' ? state : JSON.stringify(state),
      questions: [{ criterion: instructions, options }],
    }
  })
// Compare byte for byte with the payloads exported by the original Rust loader.
assert.equal(
  sha256(`${inputs.map((r) => JSON.stringify(r)).join('\n')}\n`),
  'daa7dfb3eb3e339db997bc6be2b0ff628425a176c6a53f315230aab668a3633f',
)
if (process.argv[3] === '--check-inputs') process.exit(0)

async function decide(mode, i) {
  const request = { ...inputs[i] }
  if (mode === 'enhanced') request.escalate_below_confidence = 0.9
  if (mode === 'fast') request.mode = 'fast'
  const start = performance.now()
  const response = await fetch('http://127.0.0.1:18619/v1/systemone', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal: AbortSignal.timeout(300000),
  })
  const data = await response.json()
  const row = { mode, i, status: response.status, ms: Math.round(performance.now() - start) }
  if (!response.ok) return { ...row, error: data }
  const decision = data.decisions[0]
  for (const answer of [decision, decision.escalation].filter(Boolean)) {
    assert.equal(answer.selected_option, request.questions[0].options[answer.selected_option_index])
  }
  const attempted = mode === 'enhanced' && decision.confidence < 0.9
  assert.ok(!(decision.escalation && decision.escalation_error))
  assert.equal(Boolean(decision.escalation || decision.escalation_error), attempted)
  return {
    ...row,
    index: decision.selected_option_index,
    probabilities: decision.probabilities,
    second: decision.escalation?.selected_option_index ?? null,
    escalationError: decision.escalation_error ?? null,
  }
}

const results = []
for (const mode of ['balanced', 'enhanced', 'fast']) {
  for (let i = 0; i < inputs.length; i += 8) {
    results.push(...(await Promise.all(inputs.slice(i, i + 8).map((_, n) => decide(mode, i + n)))))
  }
}
console.log(JSON.stringify(results, null, 2))
