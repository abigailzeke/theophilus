// Makes the readme's pictures of the App again, from the App as it is built:
//
//   npm run build && node scripts/readme-pictures.mjs [name ...]
//
// in web/, or `node web/scripts/readme-pictures.mjs` from the root of a repository
// whose App is built. It writes each picture that is named, or all of them, to
// docs/app/, four to a name: <name>.webp is wide, for a desktop, and
// <name>-phone.webp narrow, for a phone, and each has a twin for the dark theme
// that ends in -dark. The readme gives a reader the one of the four that fits.
//
// GitHub draws a readme 838 points wide in a desktop's window and 324 in a phone's
// of 390. So the App is photographed in windows about that wide, where its words
// stay large enough to be read, and never on a whole screen made small; and each
// screen is taken at the size at which it stands in its picture, so that nothing
// is scaled. A picture is twice as large as GitHub draws it, for a dense screen.
//
// readme/life.mjs is the sample life that they show, readme/screens.mjs brings the
// App to each view and photographs it, and readme/stage.mjs sets the screens in a
// picture. Chrome is the one on this machine (CHROME_PATH), started headless with
// a profile of its own in a temporary folder; it opens no window.

import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from '../e2e/chrome.mjs'
import { openScreens } from './readme/screens.mjs'
import { doorway, drawn, row } from './readme/stage.mjs'

const OUT = fileURLToPath(new URL('../../docs/app/', import.meta.url))
const WIDE = 838
const NARROW = 390
const SCALE = 2

const inWindow = (view, width, height) => ({ view, width, height, isPhone: false })
const onPhone = (view, height) => ({ view, width: 393, height, isPhone: true })

const LINE = { wide: ['A self-hosted', 'personal AI agent', 'that never forgets.'], narrow: ['A self-hosted personal AI agent', 'that never forgets.'] }
const header = doorway(onPhone('conversation', 785), 'Theophilus', LINE)

// Each picture: what stands in it, wide and narrow. A window is as high as leaves
// no word cut by the App's top or by the bar at its foot, though the edge of a tile
// may show there; the dashboard's ends under a row of its tiles; and the
// conversation's, on a phone, between two of its messages.
const PICTURES = {
  header: { wide: header, narrow: header },
  dashboard: { wide: row(inWindow('dashboard', 900, 652)), narrow: row(onPhone('dashboard', 932)) },
  conversation: { wide: row(inWindow('recalled', 900, 672)), narrow: row(onPhone('recalling', 898)) },
  arranging: { wide: row(inWindow('moving', 760, 640), onPhone('sizing', 758)), narrow: row(onPhone('sizing', 758)) },
  answering: { wide: row(onPhone('answering', 597), onPhone('stopping', 585)), narrow: row(onPhone('answering', 597)) },
}
const FORMS = [
  { form: 'wide', width: WIDE, ending: '' },
  { form: 'narrow', width: NARROW, ending: '-phone' },
]
const THEMES = [
  { theme: 'light', ending: '' },
  { theme: 'dark', ending: '-dark' },
]

const named = process.argv.slice(2)
const unknown = named.filter((name) => !Object.hasOwn(PICTURES, name))
if (unknown.length) throw new Error(`no picture is named ${unknown.join(' or ')}: there are ${Object.keys(PICTURES).join(', ')}`)

await mkdir(OUT, { recursive: true })
const chrome = await launchChrome('theophilus-readme')
try {
  const screens = await openScreens(chrome.browser)
  try {
    for (const name of named.length ? named : Object.keys(PICTURES)) {
      for (const { form, width, ending: ofForm } of FORMS) {
        for (const { theme, ending: ofTheme } of THEMES) {
          const file = `${name}${ofForm}${ofTheme}.webp`
          const picture = await drawn(chrome.browser, screens.photograph, PICTURES[name][form], width, theme, SCALE)
          await writeFile(path.join(OUT, file), picture)
          console.log(`${file}, ${Math.round(picture.length / 1024)} KB`)
        }
      }
    }
  } finally {
    await screens.close()
  }
} finally {
  await chrome.close()
}
