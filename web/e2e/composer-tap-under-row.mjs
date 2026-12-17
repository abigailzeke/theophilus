// A tap on the box's card under its row, at the phone sizes where the
// row is one line: the card's own padding, as top-and-box-edges.mjs taps
// it at 402 points, where the week's ring wraps to a second line. The tap
// belongs to the box and puts the caret in it; it opens no menu. Run after
// `npm run build`: node e2e/composer-tap-under-row.mjs. APP may name
// another build to drive.

import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(process.env.APP ?? path.resolve(HERE, '../../src/theophilus/app_files'))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const results = []
function record(name, ok, detail) {
  results.push(ok)
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail ? ` (${detail})` : ''}`)
}

const chrome = await launchChrome('theophilus-composer-tap')
try {
  for (const width of [402, 430, 440]) {
    const stub = createStub({ root: APP, fixtures })
    stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
    stub.state.models.chosen = { conversation: 'opus' }
    stub.state.session = 'open'
    stub.state.context = { tokens: 30000, window: 200000 }
    const url = await stub.start()
    const context = await chrome.browser.createBrowserContext()
    try {
      const page = await context.newPage()
      await page.emulate({ viewport: { width, height: 874, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, userAgent: await chrome.browser.userAgent() })
      await page.goto(url, { waitUntil: 'networkidle0' })
      await page.waitForSelector('[data-testid=model-menu-trigger]')
      await page.$eval('#composer-text', (box) => {
        box.value = 'Three words here'
        box.dispatchEvent(new Event('input'))
      })
      await sleep(150)
      await page.evaluate(() => document.activeElement?.blur())
      const card = await page.$eval('[data-testid=composer-card]', (element) => element.getBoundingClientRect().toJSON())
      const [x, y] = [card.left + 40, card.bottom - 2]
      await page.touchscreen.tap(x, y)
      await sleep(400)
      const seen = await page.evaluate(() => ({ menu: Boolean(document.querySelector('[role=menu]')), focus: document.activeElement?.id || document.activeElement?.localName }))
      record(`at ${width} points, a tap on the card's padding under the row puts the caret in the box and opens no menu`, !seen.menu && seen.focus === 'composer-text', `tap at ${x.toFixed(0)},${y.toFixed(0)}: menu ${seen.menu ? 'open' : 'shut'}, focus on ${seen.focus}`)
    } finally {
      await context.close()
      await stub.stop()
    }
  }
} finally {
  await chrome.close()
}
const failed = results.filter((ok) => !ok).length
console.log(`${results.length - failed} passed, ${failed} failed`)
process.exit(failed ? 1 : 0)
