// The kit's toolbar, kit/pages/toolbar.vue, driven by e2e/kit.mjs in each of
// its modes, on a glass and by itself. It is named, and is one stop of the Tab
// key: the arrows go along it from each control to the next, one that is held
// among them, and from its end round to its start, and Tab leaves it and comes
// back to the control it was left at. A press acts, by the keyboard too; one
// on a held control does not, and leaves the focus there; and of the few of
// which one is on, a press on another turns that one on, and a press on the
// one that is on says nothing. That one's face is filled with the green, its
// mark 3 to 1 on it, and each control focused by the keyboard draws a ring 3
// to 1 against what is round it.

const BARS = ['glass', 'plain']

export default async function toolbar(kit) {
  const { page, check, state, press, tabTo, settle, shoot, section } = kit
  const focused = () => page.evaluate(() => document.activeElement.getAttribute('aria-label') ?? document.activeElement.textContent.trim())
  const keys = async (...names) => {
    const seen = []
    for (const name of names) {
      await page.keyboard.press(name)
      seen.push(await focused())
    }
    return seen
  }
  for (const bar of BARS) {
    const root = state(`toolbar-${bar}`)
    const control = (name) => `${root} [aria-label="${name}"]`
    const said = () => page.$eval(`${root} [data-testid=said]`, (line) => line.textContent.replace('Said: ', ''))

    const named = await page.$eval(`${root} [role=toolbar]`, (element) => [element.getAttribute('aria-label'), ...[...element.querySelectorAll('[role=group]')].map((group) => group.getAttribute('aria-label')), element.querySelectorAll('[tabindex="0"]').length])
    check(`${bar}: it is named, and so are the few of which one is on, and it has one stop of the Tab key`, named[0] === `A thing, ${bar}` && named[1] === 'Shape' && named[2] <= 1, named.join())

    await tabTo(`${root} button`)
    const first = await focused()
    const along = await keys('ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowLeft')
    check(`${bar}: the arrows go along it from each control to the next, a held one among them, and round`, [first, ...along].join() === 'Words,Back,On,Shape one,Shape two,Shape three,Words,Shape three', [first, ...along].join())
    // The line under it takes the focus for now, since Tab from the last thing
    // on a page leaves the page, and comes back to it at its other end.
    await page.$eval(`${root} [data-testid=said]`, (line) => (line.tabIndex = 0))
    await page.$eval(control('Shape two'), (button) => button.focus())
    await page.keyboard.press('Tab')
    const next = await page.evaluate(() => document.activeElement.dataset.testid)
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    check(`${bar}: Tab leaves it for what comes after, and comes back to the control it was left at`, next === 'said' && (await focused()) === 'Shape two', JSON.stringify([next, await focused()]))
    await page.$eval(`${root} [data-testid=said]`, (line) => line.removeAttribute('tabindex'))

    await press(control('On'))
    await press(control('Back'))
    await page.$eval(control('Back'), (button) => button.focus())
    await keys('Enter', 'Space')
    const held = [await said(), await focused()]
    check(`${bar}: a press acts, and none on a held control does, which keeps the focus`, held.join() === 'on,Back', held.join())

    const on = () => page.$$eval(`${root} [role=group] button`, (buttons) => buttons.filter((button) => button.getAttribute('aria-pressed') === 'true').map((button) => button.getAttribute('aria-label')))
    const was = await on()
    await press(control(was[0]))
    const same = [await said(), ...await on()]
    await press(control('Shape three'))
    const now = [await said(), ...await on()]
    check(`${bar}: of the few of which one is on, a press on that one says nothing, and one on another turns it on`, was.length === 1 && same.join() === `on,${was[0]}` && now.join() === 'on three,Shape three', JSON.stringify([was, same, now]))

    const look = await page.$eval(control('Shape three'), (button) => {
      const face = getComputedStyle(button, '::before').backgroundColor
      return { face, green: window.kit.token('primary'), mark: window.kit.ratio(window.kit.parse(getComputedStyle(button).color), window.kit.parse(face)) }
    })
    check(`${bar}: the one that is on is filled with the green, its mark 3 to 1 on it`, look.face === look.green && look.mark >= 3, JSON.stringify(look))
    const rings = []
    for (const name of ['Words', 'Back', 'On', 'Shape one', 'Shape three']) {
      await page.$eval(root, (element) => element.querySelector('button').focus({ focusVisible: true }))
      for (let step = 0; step < 6 && (await focused()) !== name; step += 1) await page.keyboard.press('ArrowRight')
      await settle()
      const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring') }))
      if (!(ring.style !== 'none' && ring.width >= 2 && ring.colour === ring.ring && ring.contrast >= 3)) rings.push(`${name}: ${JSON.stringify(ring)}`)
    }
    await shoot(root, `kit-toolbar-${bar}-focused`)
    check(`${bar}: each control focused by the keyboard draws the theme's ring, 3 to 1 against what is round it`, rings.length === 0, rings.join(' | '))
    await page.evaluate(() => document.activeElement.blur())
  }
  const past = await page.$eval(section, (element) => window.e2e.pastTheSide(element.querySelectorAll('*')))
  check('and nothing of either is past the side', past.length === 0, past.join(' | '))
}
