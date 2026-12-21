// Files dropped outside the conversation and the box (lib/drop.ts): the
// window refuses their drag and their drop, so that the browser opens no
// file in the App's place; a drag the conversation or the box has taken
// is left as it is, and a drag of anything but files is not the window's.

import { afterEach, describe, expect, it } from 'vitest'
import { refuseStrayDrops } from '../../src/lib/drop'

let stop = () => {}
afterEach(() => {
  stop()
  document.body.innerHTML = ''
})

// A drag event of the given types, which jsdom has no DataTransfer for.
function dragOf(name: string, types: string[]) {
  const event = new Event(name, { bubbles: true, cancelable: true }) as DragEvent
  Object.defineProperty(event, 'dataTransfer', { value: { types, dropEffect: 'copy' } })
  return event
}

describe('a drop outside the conversation and the box', () => {
  it('is refused: its drag shows no drop, and its drop is never the browser’s', () => {
    stop = refuseStrayDrops()
    const top = document.body.appendChild(document.createElement('header'))
    const over = dragOf('dragover', ['Files'])
    const drop = dragOf('drop', ['Files'])
    top.dispatchEvent(over)
    top.dispatchEvent(drop)
    expect([over.defaultPrevented, over.dataTransfer?.dropEffect, drop.defaultPrevented]).toEqual([true, 'none', true])
  })

  it('leaves a drag the conversation or the box has taken, and a drag of words', () => {
    stop = refuseStrayDrops()
    const box = document.body.appendChild(document.createElement('form'))
    box.addEventListener('dragover', (event) => {
      event.preventDefault()
      ;(event as DragEvent).dataTransfer!.dropEffect = 'copy'
    })
    const taken = dragOf('dragover', ['Files'])
    box.dispatchEvent(taken)
    const words = dragOf('drop', ['text/plain'])
    document.body.dispatchEvent(words)
    expect([taken.dataTransfer?.dropEffect, words.defaultPrevented]).toEqual(['copy', false])
  })
})
