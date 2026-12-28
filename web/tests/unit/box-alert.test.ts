// What went wrong in the message box, on its band (BoxAlert), as jsdom sees it:
// heard as it comes, with a mark that is for the eye alone; one sentence as it
// is, several as a list, and each of them once. How it looks is
// e2e/under-the-box.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import BoxAlert from '../../src/components/BoxAlert.vue'
import { mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function band(...sentences: string[]) {
  made?.unmount()
  made = await mount(() => h(BoxAlert, { sentences, 'data-testid': 'said' }))
  const root = made.root.querySelector<HTMLElement>('[data-testid=said]')!
  return { slot: root.dataset.slot, role: root.getAttribute('role'), marks: [...root.querySelectorAll('svg')].map((mark) => mark.getAttribute('aria-hidden')), list: [...root.querySelectorAll('li')].map((each) => each.textContent!.trim()), says: root.textContent!.trim() }
}

describe('the band of what went wrong in the box', () => {
  it('is the kit’s alert, with one mark that is not heard, and one sentence is no list', async () => {
    expect(await band('Could not stop the reply.')).toEqual({ slot: 'alert', role: 'alert', marks: ['true'], list: [], says: 'Could not stop the reply.' })
  })

  it('lists several, in their order, each once', async () => {
    expect((await band('One.', 'Two.', 'One.')).list).toEqual(['One.', 'Two.'])
    expect(await band('One.', 'One.')).toMatchObject({ list: [], says: 'One.' })
  })
})
