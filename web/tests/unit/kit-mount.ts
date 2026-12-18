// Mounts what a render function draws into the document, for the kit's
// own tests, and takes it out again.

import { createApp, nextTick, type VNode } from 'vue'

// Waits past the millisecond in which what was just drawn was mounted, as
// a person's press always comes later than that: Vue lets an event pass the
// second of two listeners on one element only when it came after the
// millisecond in which they were attached.
export function pastTheMountingMillisecond() {
  return new Promise((resolve) => setTimeout(resolve, 2))
}

export async function mount(render: () => VNode | VNode[]) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render })
  app.mount(root)
  await nextTick()
  await pastTheMountingMillisecond()
  return {
    root,
    unmount() {
      app.unmount()
      root.remove()
    },
  }
}

// The classes of an element, as a list.
export function classes(element: Element | null) {
  return [...(element?.classList ?? [])]
}

// Lets a task pass, for what a part does after an event.
export function settle() {
  return new Promise((resolve) => setTimeout(resolve, 0)).then(() => nextTick())
}
