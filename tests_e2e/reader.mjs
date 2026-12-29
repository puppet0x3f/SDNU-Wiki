import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { chromium } from 'playwright'
import { start } from '../scripts/rag-dev.mjs'

assert.equal(process.argv[2] || 'reader', 'reader', '支持的测试组为 reader')
const server = await start({ test: true })
const browserErrors = []
const goto = async (page, path) => {
  await page.goto(server.url + '#' + path)
}
const section = async (page, index, title) => {
  const target = page.locator('#section-' + index + '.cited')
  await target.waitFor()
  assert.equal(await target.textContent(), title)
  await page.waitForFunction((i) => {
    const box = document.getElementById('section-' + i)?.getBoundingClientRect()
    return box && box.top > 55 && box.bottom < innerHeight
  }, index)
  assert.equal(await page.locator('.toc .here').textContent(), title)
}
const run = async (page, question) => {
  await page.getByLabel('输入问题').fill(question)
  await page.getByRole('button', { name: '查找答案' }).click()
}
const layout = async (page) =>
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
const pages = []
let browser
try {
  browser = await chromium.launch(existsSync(chromium.executablePath()) ? {} : { channel: 'chrome' })
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: width > 600 ? 900 : 844 } })
    pages.push(page)
    page.setDefaultTimeout(5500)
    page.on('pageerror', (e) => browserErrors.push(e.message))
    await page.goto(server.url)
    if (width < 600) await page.getByLabel('导航菜单').click()
    await page.getByRole('link', { name: '问资料', exact: true }).click()
    await page.locator('.ask-meta').waitFor()
    await layout(page)
    const icp = page.getByRole('link', { name: '闽ICP备2026054762号' })
    assert.equal(await icp.getAttribute('href'), 'https://beian.miit.gov.cn/')
    await page.locator('.ask-example').first().click()
    assert.match(await page.locator('.ask-quote').innerText(), /36 − 8 = 28 字节/)
    assert(!page.url().includes('UDP'))
    await page.getByLabel('查看证据 1').click()
    assert.match(await page.locator('.ask-passage').innerText(), /UDP 首部固定/)
    await page.locator('.ask-source').click()
    await section(page, 1, '验算长度')
    await layout(page)
    await page.goBack()
    await page.locator('.ask-quote').waitFor()
    assert.match(await page.getByLabel('输入问题').inputValue(), /UDP/)
    await page.goForward()
    await section(page, 1, '验算长度')
    await page.reload()
    await section(page, 1, '验算长度')
    await page.getByRole('link', { name: '问本篇' }).click()
    await page.locator('.ask-limit').waitFor()
    await run(page, '目的端口是多少？')
    assert.match(await page.locator('.ask-quote').innerText(), /目的端口为 53/)
    await page.locator('.ask-source').click()
    await section(page, 0, '读一个首部')
    await goto(page, '/course/network/udp?section=2')
    await section(page, 2, '独立练习')
    await goto(page, '/course/network/udp?section=300')
    await page.getByText('小节位置已变更', { exact: false }).waitFor()
    await page.getByLabel('阅读主题').selectOption('dark')
    assert.equal(await page.locator('.wiki').getAttribute('data-theme'), 'dark')
    await page.getByLabel('阅读主题').selectOption('light')
    await goto(page, '/ask')
    await run(page, '北大 2026 年夏令营报名截止时间？')
    assert.match(await page.locator('.ask-quote').innerText(), /已结束.*2026-06-15 17:00/)
    assert.match(
      await page.getByRole('link', { name: '学院原文' }).getAttribute('href'),
      /^https:\/\/cs\.pku\.edu\.cn\//,
    )
    await page.getByRole('link', { name: '站内通知' }).click()
    await page.getByRole('link', { name: '核对截止时间' }).click()
    await page.locator('.ask-limit').waitFor()
    await page.getByRole('button', { name: '查找答案' }).click()
    await page.locator('.ask-quote').waitFor()
    assert.equal(await page.locator('.ask-answer').count(), 1)
    await page.getByLabel('解除范围限制').click()
    await page.getByRole('button', { name: '保研通知', exact: true }).click()
    await run(page, '现在哪些还在报名？')
    await page.getByText('本站未查到', { exact: false }).waitFor()
    assert.equal(await page.locator('.ask-quote').count(), 0)
    await page.getByRole('button', { name: '课程资料', exact: true }).click()
    await run(page, '弦理论和量子纠缠')
    await page.locator('.ask-missing').first().waitFor()
    await layout(page)
    console.log('PASS', width, '原文、引用、重载、历史导航、限定范围、主题、通知及空结果')
  }

  const page = pages[0]
  // The C04 synthetic text is intercepted in this browser only, never stored under public/.
  await page.route('**/files/udp.md', (r) =>
    r.fulfill({ path: 'eval/fixtures/duplicate.md', contentType: 'text/markdown' }),
  )
  await goto(page, '/course/network/udp?section=1')
  await section(page, 1, '同名小节')
  assert.equal(await page.locator('.markdown h2').count(), 2)
  assert.match(await page.locator('#section-1 + p').innerText(), /第二个定位词/)
  await page.reload()
  await section(page, 1, '同名小节')
  await goto(page, '/course/network/udp?section=0')
  await section(page, 0, '同名小节')
  await page.goBack()
  await section(page, 1, '同名小节')
  await page.goForward()
  await section(page, 0, '同名小节')
  await page.unroute('**/files/udp.md')
  console.log('PASS C04 代码块、同名标题与浏览器历史')

  await goto(page, '/search?q=量子通信')
  await page.getByRole('link', { name: '试试资料问答' }).click()
  assert.equal(await page.getByLabel('输入问题').inputValue(), '量子通信')
  assert(!page.url().includes('q='))
  let release
  const hold = new Promise((resolve) => {
    release = resolve
  })
  await page.route(
    '**/api/rag/v1/ask',
    async (route) => {
      await hold
      await route.abort().catch(() => {})
    },
    { times: 1 },
  )
  const request = page.waitForRequest('**/api/rag/v1/ask')
  await run(page, '临时问题')
  await request
  await page.getByRole('button', { name: '取消', exact: true }).click()
  release()
  await run(page, 'UDP 长度为 36 字节时，应用数据有多长？')
  await page.locator('.ask-quote').waitFor()
  assert(!(await page.evaluate(() => JSON.stringify(localStorage).includes('临时问题'))))
  console.log('PASS 普通搜索转入、取消及后续请求')

  await server.stopBackend()
  for (const p of pages) {
    await goto(p, '/ask')
    await p.reload()
    await p.getByText('本地检索服务暂不可用', { exact: false }).waitFor()
    await goto(p, '/course/network/udp')
    await p.locator('.markdown h2').first().waitFor()
    await p.getByLabel('搜索课程与资料').fill('二叉树')
    await p.getByLabel('搜索课程与资料').press('Enter')
    await p.locator('.doc h1').getByText('二叉树遍历与重建').waitFor()
    await goto(p, '/notices')
    await p.locator('button.save').first().click()
    await goto(p, '/saved')
    await p.locator('.newsTitle').first().waitFor()
    await layout(p)
  }
  assert.deepEqual(browserErrors, [])
  console.log('PASS 停止真实后端后，桌面和手机仍可搜索、阅读、查看公告及收藏')
} finally {
  await browser?.close()
  await server.stop()
}
