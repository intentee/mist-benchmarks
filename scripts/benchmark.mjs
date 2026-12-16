import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { once } from 'node:events'
import { request } from 'node:http'
import { createInterface } from 'node:readline'

const [engine, portArg, protocol = 'original', ...extra] = process.argv.slice(2)
const port = Number(portArg ?? 18619)
assert.ok(
  ['mist', 'vllm', 'basalt'].includes(engine) &&
    Number.isInteger(port) &&
    port > 0 &&
    port < 65536 &&
    !extra.length,
)
assert.ok(['original', '--replicate', '--quick'].includes(protocol))
const replicate = protocol === '--replicate'
const quick = protocol === '--quick'
const model = 'qwen4-35b-a3b'
const tasks = [
  'merge overlapping intervals and return them in order',
  'parse comma-separated fields including quoted fields and escaped quotes',
  'group log entries by date and count requests per status code',
  'find the shortest path in a graph using breadth-first search',
  'recursively list all files in a directory, skipping symbolic links',
  'validate and normalize a list of HTTP URLs, removing duplicates',
  'read JSON lines from a file and count occurrences of each event type',
  'compute rolling averages for a time series with missing values',
]

function payload(clients, trial, client, index) {
  const id = [clients, trial, client, index].join('-')
  const name = createHash('sha256').update(id).digest('hex').slice(0, 12)
  const task = tasks[(2 * (trial - 1) + 2 * client + index + 8) % tasks.length]
  const prompt = `# ${name}.py
# Write Python functions to ${task}.
# Include docstrings, examples, and unit tests covering edge cases.

from typing import `
  return JSON.stringify({
    model,
    prompt,
    temperature: 0,
    max_tokens: 128,
    stream: true,
    stream_options: { include_usage: true },
  })
}

const round = (value) => Number(value.toFixed(3))
function median(values) {
  const sorted = values.toSorted((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
}

async function completion(body) {
  const start = performance.now()
  const req = request({
    hostname: '127.0.0.1',
    port,
    path: '/v1/completions',
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    signal: AbortSignal.timeout(120000),
  })
  const response = once(req, 'response')
  req.end(body)
  const [res] = await response
  let firstMs,
    finish,
    usage,
    done = false
  let text = ''
  for await (const line of createInterface({ input: res, crlfDelay: Infinity })) {
    if (res.statusCode !== 200) throw new Error(`HTTP ${res.statusCode} ${line}`)
    if (!line.startsWith('data:')) continue
    const data = line.slice(5).trim()
    if (data === '[DONE]') {
      done = true
      continue
    }
    const chunk = JSON.parse(data)
    if (chunk.error) throw new Error(data)
    const choice = chunk.choices?.[0]
    if (choice?.text) {
      firstMs ??= round(performance.now() - start)
      if (replicate || quick) text += choice.text
    }
    if (choice?.finish_reason) finish = choice.finish_reason
    if (chunk.usage) usage = chunk.usage
  }
  const ms = round(performance.now() - start)
  assert.ok(done && firstMs > 0 && usage?.prompt_tokens > 0)
  assert.equal(usage.completion_tokens, 128)
  assert.equal(finish, 'length')
  const result = {
    input: usage.prompt_tokens,
    output: usage.completion_tokens,
    ms,
    firstMs,
    finish,
  }
  if (replicate || quick) result.textHash = createHash('sha256').update(text).digest('hex')
  return result
}

async function measure(clients, trial, warmup = false) {
  const batches = Array.from({ length: clients }, (_, client) =>
    Array.from({ length: warmup ? 1 : 2 }, (_item, index) =>
      payload(clients, trial, client, index),
    ),
  )
  const start = performance.now()
  const responses = await Promise.all(
    batches.map(async (batch) => {
      const results = []
      for (const body of batch) results.push(await completion(body))
      return results
    }),
  )
  const ms = round(performance.now() - start)
  const requests = responses.flat()
  const total = requests.reduce((sum, r) => sum + r.output, 0)
  const tps = round((total * 1000) / ms)
  if (!warmup) console.error(engine, clients, trial, tps)
  return { clients, trial, ms, total, tps, medianMs: median(requests.map((r) => r.ms)), requests }
}

const trials = []
const levels = quick ? [1, 8, 32, 64] : [1, 2, 4, 8, 16, 32, 64]
if (replicate) {
  // 44 clients checks the queue boundary observed on vLLM without speculation.
  levels.splice(-1, 0, 44)
  for (const clients of levels) await measure(clients, 7, true)
  // Each level occupies each position once, with every pair of neighbors in both orders.
  for (let block = 0; block < 8; block++) {
    for (const offset of [0, 1, 7, 2, 6, 3, 5, 4]) {
      trials.push(await measure(levels[(block + offset) % 8], block + 8))
    }
  }
} else {
  for (const clients of levels) {
    await measure(clients, 0, true)
    for (let trial = 1; trial <= 3; trial++) trials.push(await measure(clients, trial))
  }
}

const summary = levels.map((clients) => {
  const samples = trials.filter((t) => t.clients === clients)
  const requests = samples.flatMap((s) => s.requests)
  return {
    clients,
    tps: median(samples.map((s) => s.tps)),
    medianMs: round(median(requests.map((r) => r.ms))),
    medianFirstMs: round(median(requests.map((r) => r.firstMs))),
  }
})
console.log(JSON.stringify({ engine, model, protocol, summary, trials }, null, 2))
