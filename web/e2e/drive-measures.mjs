// The shared measures of e2e/drive.mjs and e2e/pixels.mjs held to what they
// say, on small pages of their own: `unseen` calls drawn what is drawn and
// unseen what is not, `controls` measures every control a press can land on,
// `audit` reads words and a placeholder in a colour that is mixed, on a ground
// that is, `footEdge` is the foot's upper edge, or the screen's own end where
// there is no foot, `listen` hears a policy violation, and each measure that
// takes a picture reads what is whole in the window with the window as it
// stands. Headless
// Chrome with a profile of its own; no App and no server. Each check is named,
// and one that fails says what it found. Run: node e2e/drive-measures.mjs.

import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import puppeteer from 'puppeteer-core'
import { heard, listen, measure } from './drive.mjs'
import { drawnAt, edgeDrawn, inksOff, leastUnder, lineSeen, sharpest } from './pixels.mjs'

const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-drive-measures-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail ? ` (${detail})` : ''}`)
}

// A page of the given body, under a policy that refuses a style attribute,
// listened to as a drive listens, with the measures in it.
async function open(body) {
  const page = await browser.newPage()
  await listen(page)
  await measure(page)
  const html = `<!doctype html><meta http-equiv="Content-Security-Policy" content="style-src-attr 'none'"><style>${STYLE}</style>${body}`
  await page.goto(`data:text/html,${encodeURIComponent(html)}`)
  return page
}

const STYLE = `
  body { background: #fff; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .static-clip { clip: rect(0 0 0 0); }
  .hidden { visibility: hidden; }
  .shown { visibility: visible; }
  .item { display: block; width: 120px; height: 20px; }
  .on-black { background: #000; color: #fff; }
  .lined { width: 120px; height: 40px; outline: 1px solid #000; background: #fff; }
  .on-grey { background: #767676; color: #fff; margin-top: 200vh; }
  .on-mixed { background: color-mix(in oklab, #000 60%, transparent); color: #fff; }
  .mixed, .mixed::placeholder { color: color-mix(in oklab, #fff 80%, transparent); }
  .mixed { min-width: 44px; min-height: 44px; border: 0; background: none; }
  .foot { position: fixed; inset: auto 0 0; height: 80px; }
`

try {
  const page = await open(`
    <p id="sr-only" class="sr-only">Kept for a screen reader</p>
    <div hidden><p id="not-displayed">Not displayed</p></div>
    <p id="static-clip" class="static-clip">A clip only an absolutely placed box obeys</p>
    <div class="hidden"><p id="shown-in-hidden" class="shown">Drawn inside a hidden parent</p></div>
    <div role="menu"><div id="menu-item" class="item" role="menuitemradio" tabindex="-1" aria-checked="true">Opus</div></div>
  `)
  const unseen = await page.evaluate(() =>
    Object.fromEntries(['sr-only', 'not-displayed', 'static-clip', 'shown-in-hidden'].map((id) => [id, window.e2e.unseen(document.getElementById(id))])),
  )
  record('unseen: text kept only for a screen reader is unseen', unseen['sr-only'] === true, JSON.stringify(unseen))
  record('unseen: text not displayed is unseen', unseen['not-displayed'] === true, JSON.stringify(unseen))
  record('unseen: text under a clip that does not apply to it, since it is not absolutely placed, is drawn', unseen['static-clip'] === false, JSON.stringify(unseen))
  record('unseen: text made visible inside a hidden parent is drawn', unseen['shown-in-hidden'] === false, JSON.stringify(unseen))

  const small = await page.evaluate(() => window.e2e.controls().problems)
  record('controls: a menu item of 120 by 20, which a press lands on, is measured', small.some((line) => line.includes('Opus')), JSON.stringify(small))

  // White on black let through to the page's white by two fifths, a grey of 102,
  // is 5.74 to 1, and white let through to that by a fifth is 4.37.
  const tinted = await open('<div class="on-mixed"><p>Whole</p><p class="mixed">Let through</p><input class="mixed" placeholder="A placeholder"></div><footer data-testid="foot" class="foot"></footer>')
  const { problems, mixed, whole } = await tinted.evaluate(() => {
    const [whole, mixed] = document.querySelectorAll('p')
    const lowest = (element) => window.e2e.contrast([element]).lowest.toFixed(2)
    return { problems: window.e2e.audit().problems, whole: lowest(whole), mixed: lowest(mixed) }
  })
  record('contrast: words on a ground that is mixed, and in an ink that is, have the contrast of what is seen', whole === '5.74' && mixed === '4.37', JSON.stringify({ whole, mixed }))
  record('audit: words and a placeholder in an ink that is mixed, short of 4.5 to 1 on a ground that is, are each said so', JSON.stringify(problems) === JSON.stringify(['contrast 4.37: "Let through" (p)', 'contrast 4.37: the placeholder "A placeholder"']), JSON.stringify(problems))
  const edges = [await tinted.evaluate(() => innerHeight - window.e2e.footEdge()), await page.evaluate(() => innerHeight - window.e2e.footEdge())]
  record('footEdge: the foot\'s upper edge, and the screen\'s own end on a page that has none', JSON.stringify(edges) === '[80,0]', JSON.stringify(edges))
  await tinted.close()

  await page.evaluate(() => document.body.setAttribute('style', 'outline: 0'))
  await new Promise((resolve) => setTimeout(resolve, 200))
  record('listen: a style attribute the policy refuses is heard', heard.some((line) => line.includes('Content Security Policy refused')), heard.join(' | '))
  await page.close()

  // White words on black and a black line round white in the window, and white
  // words on a grey far past its foot.
  const words = await open('<div id="near" class="on-black"><p>Near</p></div><div id="lined" class="lined"></div><div id="far" class="on-grey"><p>Far</p></div>')
  await words.evaluate(() => {
    window.sized = 0
    addEventListener('resize', () => (window.sized += 1))
  })
  // How often the window has been given another size so far.
  const sized = () => words.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve(window.sized)))))
  const least = async (selector) => {
    const [word] = await leastUnder(words, await inksOff(words, selector))
    return { ratio: word.ratio.toFixed(2), sized: await sized() }
  }
  const near = await least('#near')
  record('leastUnder: words whole in the window are read in it as it stands, and it is given no other size for them', near.ratio === '21.00' && near.sized === 0, JSON.stringify(near))
  const { left, top } = await words.$eval('#lined', (part) => part.getBoundingClientRect().toJSON())
  for (const [name, read, meant] of [
    ['drawnAt', () => drawnAt(words, [{ x: left - 1, y: top + 9 }, { x: left + 9, y: top + 9 }]), [[0, 0, 0], [255, 255, 255]]],
    ['edgeDrawn', () => edgeDrawn(words, '#lined'), { dark: 255, bright: 0 }],
    ['lineSeen', () => lineSeen(words, '#lined'), 21],
    ['sharpest', () => sharpest(words, { x: left - 4, y: top + 9, width: 20, height: 9 }), 255],
  ]) {
    const [before, found, after] = [await sized(), await read(), await sized()]
    record(`${name}: a part whole in the window is read in it as it stands, and it is given no other size for it`, JSON.stringify(found) === JSON.stringify(meant) && after === before, JSON.stringify({ found, sized: after - before }))
  }
  const far = await least('#far')
  record('leastUnder: words past the window are read all the same', far.ratio === '4.54', JSON.stringify(far))
  await words.close()
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
