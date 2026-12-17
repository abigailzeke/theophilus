// What a user meets in the kit's controls that e2e/kit.mjs does not hold:
// the switch's name as Chrome's accessibility tree gives it, a label grey
// beside the held control it names, and the green round button held by
// aria-disabled, as the outline one already is. The page is the kit's, as
// `npm run kit:build` builds it into kit/dist, served by the stub as
// index.html under the App's policy, on a phone, in light and in dark. A
// label and a held button are made in the page from the kit's own parts,
// with their own classes, and set beside the states they copy. Each check
// is named, and one that fails says what it found. Run after
// `npm run kit:build`: node e2e/kit-held-and-named.mjs.

import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, listen, measure, quiet } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const KIT = path.resolve(HERE, '../kit/dist')
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }

const chrome = await launchChrome('theophilus-kit-held')
const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

try {
  for (const theme of ['light', 'dark']) await run(theme)
  const left = quiet()
  record(QUIET, left.length === 0, left.join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false })
} finally {
  await chrome.close()
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)

async function run(theme) {
  const where = `phone ${theme}`
  const stub = createStub({ root: KIT, fixtures })
  await stub.start()
  const context = await chrome.browser.createBrowserContext()
  const page = await context.newPage()
  try {
    await page.emulate({ viewport: PHONE, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
    await listen(page, { label: where })
    await measure(page)
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('[data-testid=kit-radio-group-held]')

    // The switch: its name is its words; aria-checked says its state, once.
    const cdp = await page.createCDPSession()
    const { nodes } = await cdp.send('Accessibility.getFullAXTree')
    const switches = nodes.filter((node) => !node.ignored && node.role?.value === 'switch').map((node) => node.name?.value)
    record(`${where}: each switch is named by its words alone, its state said once, by its checked state`,
      switches.length === 4 && switches.every((name) => name === 'A setting'), JSON.stringify(switches))

    // A label before the held control it names, as a field draws them.
    const label = await page.evaluate(() => {
      const held = document.querySelector('[data-testid=kit-input-held] input')
      const named = held.cloneNode(true)
      named.id = 'kit-held-named'
      const label = document.createElement('label')
      label.className = document.querySelector('[data-testid=kit-field-rest] [data-slot=field-label]').className
      label.htmlFor = named.id
      label.textContent = 'Name'
      held.parentElement.append(label, named)
      const style = (element) => getComputedStyle(element).color
      return { label: style(label), held: style(named), foreground: style(document.body) }
    })
    record(`${where}: a label before the held control it names is drawn grey, as the held control's words are`,
      label.label === label.held && label.label !== label.foreground, JSON.stringify(label))

    // The green round button, held by aria-disabled as the outline one may be.
    const faces = await page.evaluate(() => {
      const face = (button) => getComputedStyle(button, '::before').backgroundColor
      const held = (testid) => {
        const button = document.querySelector(`[data-testid=${testid}] button`).cloneNode(true)
        button.setAttribute('aria-disabled', 'true')
        document.querySelector(`[data-testid=${testid}]`).append(button)
        return button
      }
      return {
        green: face(document.querySelector('[data-testid=kit-button-round] button')),
        greenHeld: face(held('kit-button-round')),
        heldByDisabled: face(document.querySelector('[data-testid=kit-button-round-held] button')),
        plain: face(document.querySelector('[data-testid=kit-button-round-outline] button')),
        plainHeld: face(held('kit-button-round-outline')),
      }
    })
    record(`${where}: the green round button held by aria-disabled is not drawn green, as the outline one held so is not drawn plain`,
      faces.plainHeld !== faces.plain && faces.greenHeld !== faces.green, JSON.stringify(faces))
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}
