// Headless Chrome for a drive: the one on this machine (CHROME_PATH),
// started with a profile of its own in a temporary folder, which close()
// removes once Chrome has stopped. It opens no window.

import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import puppeteer from 'puppeteer-core'

const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

// `name` begins the profile folder's name.
export async function launchChrome(name) {
  const profile = await mkdtemp(path.join(tmpdir(), `${name}-`))
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    protocolTimeout: 60000,
    headless: true,
    userDataDir: profile,
    args: [
      '--headless=new',
      '--use-mock-keychain',
      '--password-store=basic',
      '--no-first-run',
      '--no-default-browser-check',
      '--disable-background-networking',
      '--disable-component-update',
      '--disable-sync',
      '--disable-default-apps',
      '--disable-extensions',
      '--disable-domain-reliability',
      '--disable-client-side-phishing-detection',
      '--metrics-recording-only',
      '--no-pings',
      '--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication',
    ],
  })
  return {
    browser,
    close: async () => {
      await browser.close()
      await rm(profile, { recursive: true, force: true })
    },
  }
}
