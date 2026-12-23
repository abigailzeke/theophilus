import type { InjectionKey, Ref } from 'vue'

export { default as Dialog } from './Dialog.vue'
export { default as DialogBody } from './DialogBody.vue'
export { default as DialogClose } from './DialogClose.vue'
export { default as DialogHeader } from './DialogHeader.vue'
export { default as DialogTitle } from './DialogTitle.vue'

// What a Dialog gives the parts inside it: its title's id, by which it is
// named; its title, which takes the focus as it opens; whether it is held
// open; and the way to close it.
export interface DialogContext {
  titleId: string
  title: Ref<HTMLElement | null>
  held: Readonly<Ref<boolean>>
  close: () => void
}
export const DIALOG: InjectionKey<DialogContext> = Symbol('dialog')

// A modal dialog's entrance: it rises as it fades in, its scrim with it,
// over the theme's slow time, and with reduced motion only fades, over its
// fast one. Those times are its animation's: a dialog that takes it sets
// transition-none, or its every other change would take them too.
export const dialogEntrance = 'open:animate-in open:fade-in open:duration-slow open:ease-enter motion-safe:open:slide-in-from-bottom-3 motion-reduce:open:duration-fast backdrop:animate-in backdrop:fade-in backdrop:duration-slow backdrop:ease-enter motion-reduce:backdrop:duration-fast'
