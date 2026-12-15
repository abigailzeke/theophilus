// A wait in a tab that is not in front of its browser context. Such a tab
// is hidden and draws no frames, and puppeteer's waitForFunction looks
// again only at each animation frame unless told otherwise, so in that tab
// it looks once and never again. waitBehind looks every POLL milliseconds.

export const POLL = 100

export function waitBehind(page, condition, options = {}, ...args) {
  return page.waitForFunction(condition, { ...options, polling: POLL }, ...args)
}
