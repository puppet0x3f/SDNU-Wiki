import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { noticeStatus } from '../src/noticeClock.ts'
const cases = JSON.parse(readFileSync('eval/fixtures/notice-clock.json', 'utf8'))
for (const c of cases) assert.equal(noticeStatus(c.row, c.at), c.expected, c.id)
console.log('TypeScript notice clock PASS', cases.length)
