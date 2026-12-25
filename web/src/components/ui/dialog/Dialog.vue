<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { onMounted, provide, ref, toRef, useId, watch } from 'vue'
import { cn } from '@/lib/utils'
import { DIALOG, dialogEntrance } from '.'

// A modal dialog: a plaque in the middle of the window, over the theme's
// scrim, the page's own margins round it at a phone's width, named by its
// DialogTitle. What it holds is drawn only while it is open: a
// DialogHeader and a DialogBody, which scrolls when it is taller than the
// window.
//
// It is the browser's own modal dialog, and not Reka's. The browser holds
// the focus inside it, keeps everything behind it from every press, key
// and scroll, and gives the focus back, once it closes, to where it was;
// and another of the browser's modal dialogs, as one that asks for an
// answer, may open over it and be answered, where Reka's stops every press
// on the page's body, and on a dialog of the browser's with it.
//
// It opens with the focus on its title, so that a screen reader begins at
// its name and the keys that scroll, scroll its body; the title draws no
// ring, which is a control's. Escape closes it, and so does a DialogClose,
// and it says so by `update:open`.
//
// With `scrimCloses`, a press on the dimmed page closes it too, for a
// dialog that only shows things, and never for one that needs an answer.
// The press begins and ends there, so that a selection dragged out of the
// dialog closes nothing; and it is the click that closes, and not the
// finger's lifting, whose click would then fall on what was behind.
//
// For INERT_MS after the dialog is shown it takes no press, on the dimmed
// page or on anything in it: neither its beginning nor its click comes to
// what it fell on, and neither does anything by itself, so that it moves no
// focus and selects no word. So the second tap of a double tap on what opened
// the dialog neither answers it nor closes it, and leaves it as it opened.
// What counts is when the press began. No key is held back, and Escape and a
// DialogClose close it at once by one.
//
// While it is `held`, as while something it began is on its way, none of
// them closes it, and its DialogClose is held with it. Where a browser
// closes it all the same, as one may at a second Escape, it opens again.
const props = defineProps<{
  open: boolean
  scrimCloses?: boolean
  held?: boolean
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ 'update:open': [open: boolean] }>()

// How long after the dialog is shown it takes no press, in milliseconds:
// longer than the two taps of a double tap are apart, and of its own,
// whatever time the entrance takes, with reduced motion too.
const INERT_MS = 400

const dialog = ref<HTMLDialogElement | null>(null)
const title = ref<HTMLElement | null>(null)
const titleId = useId()
provide(DIALOG, { titleId, title, held: toRef(props, 'held'), close })

function close() {
  if (!props.held) dialog.value?.close()
}

// When the dialog was last shown, by the clock that stamps events.
let shownAt = 0
function show(open: boolean) {
  const element = dialog.value
  if (!element || element.open === open) return
  if (!open) return element.close()
  element.showModal()
  shownAt = performance.now()
  title.value?.focus({ preventScroll: true })
}
watch(() => props.open, show, { flush: 'post' })
onMounted(() => show(props.open))

function closed() {
  if (props.held && props.open) show(true)
  else emit('update:open', false)
}

// Whether an event fell on the scrim, which is the dialog's own, outside
// its box.
function onScrim({ target, clientX, clientY }: MouseEvent) {
  const box = dialog.value!.getBoundingClientRect()
  return target === dialog.value && (clientX < box.left || clientX > box.right || clientY < box.top || clientY > box.bottom)
}

// The press now on its way: when it began, by the event's own stamp, since
// a busy page may come to it later, and whether that was on the scrim. One
// that began before the dialog was there is known by its click alone, and is
// as old as that. A click by a key or by a script is told by its `detail`,
// which counts presses, and is 0 for both.
let press: { at: number; isOnScrim: boolean } | null = null
const isEarly = (event: MouseEvent) => (press?.at ?? event.timeStamp) - shownAt < INERT_MS
function pressed(event: PointerEvent) {
  press = { at: event.timeStamp, isOnScrim: onScrim(event) }
  if (isEarly(event)) event.stopPropagation()
}
// Keeps an event of a press from what it fell on, and from what it does by
// itself: a mousedown moves the focus and begins a selection, and a click may
// follow a link.
function refuse(event: MouseEvent) {
  event.stopPropagation()
  event.preventDefault()
}
function clicked(event: MouseEvent) {
  if (event.detail > 0 && isEarly(event)) refuse(event)
  else if (props.scrimCloses && press?.isOnScrim && onScrim(event)) close()
  press = null
}
</script>

<template>
  <dialog
    ref="dialog"
    data-slot="dialog"
    :aria-labelledby="titleId"
    :class="cn(dialogEntrance, 'top-[env(safe-area-inset-top)] right-[max(--spacing(4),env(safe-area-inset-right))] bottom-[env(safe-area-inset-bottom)] left-[max(--spacing(4),env(safe-area-inset-left))] m-auto h-fit max-h-[calc(100dvh-env(safe-area-inset-top)-env(safe-area-inset-bottom)-var(--spacing)*8)] w-auto max-w-dialog flex-col overflow-hidden rounded-dialog bg-popover text-popover-foreground shadow-dialog outline-none transition-none backdrop:bg-scrim open:flex', props.class)"
    :closedby="props.held ? 'none' : undefined"
    @cancel.self="props.held && $event.preventDefault()"
    @close="closed"
    @pointerdown.capture="pressed"
    @mousedown.capture="isEarly($event) && refuse($event)"
    @click.capture="clicked"
  >
    <slot v-if="props.open" />
  </dialog>
</template>
