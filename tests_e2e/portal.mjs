import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { chromium } from 'playwright'
import { start } from '../scripts/rag-dev.mjs'

const server = await start({ test: true })
const errors = []
let browser
try {
  browser = await chromium.launch(existsSync(chromium.executablePath()) ? {} : { channel: 'chrome' })
  for (const width of [1440, 390]) {
    const p = await browser.newPage({ viewport: { width, height: width > 600 ? 980 : 850 } })
    p.setDefaultTimeout(5000)
    // The calendar fixtures span December 2026 and the following spring.
    await p.clock.setFixedTime(new Date('2026-12-29T10:00:00+08:00'))
    p.on('pageerror', (e) => errors.push(e.message))
    const layout = async () =>
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), p.url())
    const button = (name) => p.getByRole('button', { name, exact: true })
    const nav = async (name) => {
      if (width < 600) await button('导航菜单').click()
      await p.locator('.top nav').getByRole('link', { name, exact: true }).click()
      await p.locator('h1').getByText(name, { exact: false }).first().waitFor()
      await layout()
    }
    const story = (title) => p.locator('.story-link').filter({ hasText: title }).first()
    const index = p.getByRole('navigation', { name: '板块索引' })
    await p.goto(server.url)
    await index.waitFor()
    assert.deepEqual(await index.locator('a').evaluateAll((links) => links.map((a) => a.hash)), [
      '#/competitions',
      '#/notices',
      '#/labs',
      '#/courses',
      '#/conferences',
    ])
    assert.equal(await p.locator('main .story, main .agenda, main .quick, main .reading').count(), 0)
    await layout()
    await index.getByRole('link', { name: 'CCF 会议' }).click()
    await button('2027-01-05 截止安排').click()
    assert.equal(await p.locator('.ag-event').count(), 2)
    await button('下一个有日程的月份').click()
    assert.match(await p.locator('.month-switch').innerText(), /3 月/)
    await button('临近截止').click()
    await p.locator('button[aria-pressed=true]').filter({ hasText: '临近截止' }).waitFor()
    assert.equal(await p.locator('.story:not(:has(.live))').count(), 0)
    assert.equal(await p.locator('.story').count(), 3)
    await p.locator('.brand').click()
    await index.getByRole('link', { name: '学科竞赛' }).click()
    await story('三创赛').waitFor()
    await p.getByLabel('全部类型').selectOption('程序设计')
    await story('三创赛').waitFor({ state: 'detached' })
    await story('蓝桥杯').click()
    await p.locator('.date-row.past').waitFor()
    assert.equal(await p.locator('.date-row').count(), 2)
    assert.match(await p.locator('.date-row').last().innerText(), /2027-04-26 14:00/)
    await layout()
    await button('收藏').click()
    await p.getByLabel('我的收藏').click()
    await story('蓝桥杯').waitFor()
    await p.getByLabel('筛选板块').selectOption('conferences')
    await p.locator('.no-stories').waitFor()
    await p.getByLabel('筛选板块').selectOption('competitions')
    await story('蓝桥杯').waitFor()
    await p.reload()
    await story('蓝桥杯').waitFor()
    await nav('保研招生')
    await p.getByLabel('全部院校').selectOption('北京大学')
    await story('全国优秀大学生').waitFor({ state: 'detached' })
    await story('北京大学').click()
    await p.locator('.article h1').waitFor()
    await layout()
    await nav('导师实习')
    await p.getByLabel('全部方向').selectOption('LLM')
    await story('清华科蓝').waitFor({ state: 'detached' })
    await story('张岸').click()
    await p.locator('.open-note').getByText('长期招收', { exact: false }).waitFor()
    await nav('CCF 会议')
    await story('ICML').click()
    await p.locator('.date-row').first().waitFor()
    const date = await p.locator('.date-row').first().innerText()
    assert.match(date, /2027-01-15 19:59/)
    assert.match(date, /2027-01-14 23:59 AoE/)
    assert.equal(
      await p.getByText('查看官网原文').getAttribute('href'),
      'https://icml.cc/Conferences/2027/CallForPapers',
    )
    await layout()
    await p.locator('.brand').click()
    if (width < 600) await p.getByRole('link', { name: '搜索', exact: true }).click()
    else await p.getByLabel('搜索关键词').press('Enter')
    await button('大模型').click()
    await story('张岸').waitFor()
    const field = p.getByLabel('搜索关键词')
    await field.fill('北大 夏令营')
    await field.press('Enter')
    await story('北京大学').waitFor()
    await field.fill('二叉树')
    await field.press('Enter')
    await story('数据结构').click()
    await p.locator('.doc h1').getByText('二叉树遍历与重建').waitFor()
    await p.goto(server.url + '#/')
    await index.getByRole('link', { name: '课程资料' }).click()
    await p.locator('.resource').first().waitFor()
    assert.equal(await p.locator('.resource').count(), 9)
    await button('实验').click()
    await p.locator('.resource').filter({ hasText: '二叉树' }).waitFor({ state: 'detached' })
    assert.equal(await p.locator('.resource').count(), 2)
    await layout()
    await p.close()
    console.log('PASS', width, '首页、五大板块、日历、原始时区与北京时间、筛选、收藏、搜索跳转')
  }
  assert.deepEqual(errors, [])
} finally {
  await browser?.close()
  await server.stop()
}
