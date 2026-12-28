// @ts-nocheck: run by Node, importing a drive's helper, which the App's types do not cover.
// @vitest-environment node
//
// What e2e/drive.mjs forgives of the refusals a drive declares, heard from
// pages that stand in for Chrome's: a span opened with openRefusals takes
// every refusal of its kind under its path from its page while it is open,
// and nothing else, and has to have taken one unless it says that it may not.

import { beforeEach, describe, expect, it, vi } from 'vitest'

const DISCONNECTED = 'net::ERR_INTERNET_DISCONNECTED'
const SERVER = 'http://127.0.0.1:8000'

let drive

// A fresh helper for each test, since its lists are the drive's own.
beforeEach(async () => {
  vi.resetModules()
  drive = await import('../../e2e/drive.mjs')
})

// A page that logs what a test tells it to, once the helper listens.
async function page() {
  const on = {}
  const one = {
    evaluateOnNewDocument: async () => undefined,
    on: (event, call) => {
      on[event] = call
    },
    log: (text, path = '') => on.console({ type: () => 'error', text: () => text, location: () => ({ url: `${SERVER}${path}` }) }),
  }
  await drive.listen(one)
  return one
}

const failed = (error) => `Failed to load resource: ${error}`

describe('a span of refusals', () => {
  it('takes every refusal of its kind under its path from its page while open', async () => {
    const phone = await page()
    const away = drive.openRefusals(phone, DISCONNECTED, '/api/')
    phone.log(failed(DISCONNECTED), '/api/messages')
    phone.log(failed(DISCONNECTED), '/api/permissions')
    phone.log(failed(DISCONNECTED), '/api/messages')
    away.close()
    expect(drive.quiet()).toEqual([])
  })

  it('hears a refusal logged before it opened or after it closed', async () => {
    const phone = await page()
    phone.log(failed(DISCONNECTED), '/api/usage')
    const away = drive.openRefusals(phone, DISCONNECTED, '/api/')
    phone.log(failed(DISCONNECTED), '/api/messages')
    away.close()
    phone.log(failed(DISCONNECTED), '/api/permissions')
    expect(drive.quiet()).toEqual([
      `console error: ${failed(DISCONNECTED)} (at /api/usage)`,
      `console error: ${failed(DISCONNECTED)} (at /api/permissions)`,
    ])
  })

  it('hears a refusal of another kind, another path or another page while open', async () => {
    const [phone, mac] = [await page(), await page()]
    const away = drive.openRefusals(phone, DISCONNECTED, '/api/')
    phone.log(failed(DISCONNECTED), '/api/messages')
    phone.log(failed('the server responded with a status of 503 (Service Unavailable)'), '/api/messages')
    phone.log(failed(DISCONNECTED), '/assets/index.js')
    mac.log(failed(DISCONNECTED), '/api/messages')
    away.close()
    expect(drive.quiet()).toEqual([
      `console error: ${failed('the server responded with a status of 503 (Service Unavailable)')} (at /api/messages)`,
      `console error: ${failed(DISCONNECTED)} (at /assets/index.js)`,
      `console error: ${failed(DISCONNECTED)} (at /api/messages)`,
    ])
  })

  it('hears a policy violation while open', async () => {
    const phone = await page()
    const away = drive.openRefusals(phone, DISCONNECTED, '/api/')
    phone.log(failed(DISCONNECTED), '/api/messages')
    phone.log('Content Security Policy refused inline under style-src-attr')
    away.close()
    expect(drive.quiet()).toEqual(['console error: Content Security Policy refused inline under style-src-attr (at /)'])
  })

  it('fails when nothing was refused in it', async () => {
    const phone = await page()
    drive.openRefusals(phone, DISCONNECTED, '/api/').close()
    expect(drive.quiet()).toEqual([`refusals declared and none logged: ${DISCONNECTED} under /api/`])
  })

  it('may have nothing refused in it where it says so, and hears what comes after it all the same', async () => {
    const phone = await page()
    drive.openRefusals(phone, DISCONNECTED, '/api/', { mayBeNone: true }).close()
    expect(drive.quiet()).toEqual([])
    const away = drive.openRefusals(phone, DISCONNECTED, '/api/', { mayBeNone: true })
    phone.log(failed(DISCONNECTED), '/api/permissions')
    away.close()
    expect(drive.quiet()).toEqual([])
    phone.log(failed(DISCONNECTED), '/api/permissions')
    expect(drive.quiet()).toEqual([`console error: ${failed(DISCONNECTED)} (at /api/permissions)`])
  })

  it('fails when it was never closed, though it may have nothing refused in it', async () => {
    const phone = await page()
    drive.openRefusals(phone, DISCONNECTED, '/api/', { mayBeNone: true })
    expect(drive.quiet()).toEqual([`refusals declared and never closed: ${DISCONNECTED} under /api/`])
  })

  it('fails when it was never closed', async () => {
    const phone = await page()
    drive.openRefusals(phone, DISCONNECTED, '/api/')
    phone.log(failed(DISCONNECTED), '/api/messages')
    expect(drive.quiet()).toEqual([`refusals declared and never closed: ${DISCONNECTED} under /api/`])
  })
})
