import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync, mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { start } from '../scripts/rag-dev.mjs'
const fixture = mkdtempSync(join(tmpdir(), 'sdnu-notices-'))
const server = await start({ test: true, fixture })
const output = 'work/rag-dev/p2'
mkdirSync(output, { recursive: true })
const change = (action) =>
  execFileSync('.venv-rag/bin/python', ['-m', 'tests_rag.change_demo', fixture, action])
const errors = []
let browser
try {
  browser = await chromium.launch(existsSync(chromium.executablePath()) ? {} : { channel: 'chrome' })
  const pages = []
  for (const width of [1440, 390]) {
    const p = await browser.newPage({ viewport: { width, height: width > 600 ? 1024 : 950 } })
    p.setDefaultTimeout(5000)
    p.on('pageerror', (e) => errors.push(e.message))
    await p.route('**/data/*.json', (r) =>
      r.fulfill({
        path: join(fixture, 'data', r.request().url().split('/').at(-1)),
        contentType: 'application/json',
      }),
    )
    await p.goto(server.url + '#/ask')
    await p.getByLabel('输入问题').fill('山大 2026 年夏令营还可以报名吗？')
    pages.push(p)
  }
  async function stage(name, expected) {
    for (const p of pages) {
      const result = p.waitForResponse((r) => r.url().endsWith('/ask') && r.request().method() === 'POST')
      await p.getByRole('button', { name: '查找答案' }).click()
      const data = await (await result).json()
      assert(!JSON.stringify(data).includes('PRIVATE_BODY'))
      await p.getByText(expected, { exact: false }).first().waitFor()
      const content = await p.locator('.ask-content').innerText()
      assert(!content.includes('PRIVATE_BODY'))
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      if (name === 'pending') {
        assert(!content.includes('06-15'))
        assert(!content.includes('报名中'))
        assert.equal(data.status, 'partial')
      }
      if (name === 'approve') {
        assert(!content.includes('06-10'))
        assert.match(content, /已审版本 2/)
        assert.match(content, /2027 届/)
        assert.match(content, /已截止/)
        assert.equal(data.status, 'answered')
      }
      if (name === 'conflict') {
        assert.equal(data.status, 'conflict')
        assert.equal(await p.locator('.ask-answer').count(), 2)
        assert(!content.includes('报名中'))
      }
      if (name === 'resolve') assert.equal(await p.locator('.ask-answer').count(), 1)
      await p.screenshot({ path: join(output, name + p.viewportSize().width + '.png'), fullPage: true })
    }
    console.log('PASS', name, expected, '1440 / 390')
  }
  await stage('original', '2026-06-10 17:00')
  change('pending')
  await stage('pending', '学院原文有变化')
  change('approve')
  await stage('approve', '2026-06-15 17:00')
  for (const p of pages) {
    await p.getByRole('link', { name: '站内通知' }).click()
    await p.reload()
    await p.getByText('报名延长至', { exact: false }).waitFor()
    await p.goBack()
    await p.getByLabel('输入问题').fill('山大 2026 年夏令营还可以报名吗？')
  }
  change('conflict')
  await stage('conflict', '同一活动的公告存在冲突')
  change('resolve')
  await stage('resolve', '2026-06-13 12:00')
  for (const p of pages) {
    await p.getByRole('link', { name: '站内通知' }).click()
    await p.getByText('2026 年补充通知（模拟）', { exact: true }).waitFor()
  }
  change('withdraw')
  for (const p of pages) {
    await p.goto(server.url + '#/notice/sdu-camp-2026')
    await p.reload()
    await p.getByText('没有找到这个页面', { exact: false }).waitFor()
    await p.goto(server.url + '#/ask?notice=sdu-camp-2026')
    await p.getByRole('button', { name: '查找答案' }).click()
    await p.getByText('这条通知已不在当前公开范围内。').waitFor()
    assert.equal(await p.locator('.ask-answer').count(), 0)
  }
  assert.deepEqual(errors, [])
  console.log('PASS 撤稿后的详情页刷新和限定问答')
} finally {
  await browser?.close()
  await server.stop()
  rmSync(fixture, { recursive: true, force: true })
}
