// The App's page, index.html: what it tells the browser before anything of
// the App is drawn. What it says of the theme is appearance.test.ts's.

import { describe, expect, it } from 'vitest'
import page from '../../index.html?raw'

describe('the App’s page', () => {
  // Safari on an iPhone makes a link that calls out of whatever looks like
  // a telephone number, a number in a message or in a mail's subject among
  // them, unless the page says otherwise.
  it('has no number of it made into a link that calls', () => {
    const { head } = new DOMParser().parseFromString(page, 'text/html')
    expect([...head.querySelectorAll('meta[name=format-detection]')].map((meta) => meta.getAttribute('content'))).toEqual(['telephone=no'])
  })
})
