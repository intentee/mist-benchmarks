import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { createHash } from 'node:crypto'
import { once } from 'node:events'
import { createServer } from 'node:http'
import test from 'node:test'
import { promisify } from 'node:util'

const run = promisify(execFile)

async function fixture(t, terminator) {
  const requests = []
  const server = createServer(async (req, res) => {
    assert.equal(req.method, 'POST')
    assert.equal(req.url, '/v1/completions')
    let body = ''
    for await (const chunk of req) body += chunk
    requests.push(JSON.parse(body))
    res.writeHead(200, { 'Content-Type': 'text/event-stream' })
    res.write('data: {"choices":[{"text":"answer","finish_reason":"length"}]}\n\n')
    res.write('data: {"usage":{"prompt_tokens":50,"completion_tokens":128}}\n\n')
    res.end(terminator)
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  t.after(() => server.close())
  const args = ['scripts/benchmark.mjs', 'mist', String(server.address().port), '--quick']
  return { requests, invoke: () => run(process.execPath, args, { timeout: 30000 }) }
}

test('the development client warms each load, hashes output, and preserves prompts', async (t) => {
  const { requests, invoke } = await fixture(t, 'data: [DONE]\n\n')
  const { stdout } = await invoke()
  const result = JSON.parse(stdout)
  assert.equal(requests.length, 735)
  assert.equal(new Set(requests.map((r) => r.prompt)).size, requests.length)
  assert.ok(
    requests.every(
      (r) =>
        r.temperature === 0 &&
        r.max_tokens === 128 &&
        r.stream &&
        r.stream_options.include_usage &&
        r.prompt.endsWith('from typing import '),
    ),
  )
  const expected = createHash('sha256').update('1-1-0-0').digest('hex').slice(0, 12)
  assert.ok(
    requests[1].prompt.startsWith(
      `# ${expected}.py\n# Write Python functions to merge overlapping intervals`,
    ),
  )
  const timed = result.trials.flatMap((r) => r.requests)
  assert.equal(timed.length, 630)
  const hash = createHash('sha256').update('answer').digest('hex')
  assert.ok(timed.every((r) => r.textHash === hash))
})

test('an unfinished stream aborts the experiment', async (t) => {
  const { invoke } = await fixture(t, '')
  await assert.rejects(invoke, { code: 1 })
})
