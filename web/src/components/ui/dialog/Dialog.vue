<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { onMounted, provide, ref, toRef, useId, watch } from 'vue'
import { useFirstMoments } from '@/components/ui/first-moments'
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
// In its first moments (ui/first-moments), counted from when it is shown, it
// takes no press, on the dimmed page or on anything in it. So the second tap
// of a double tap on what opened the dialog neither answers it nor closes it,
// and leaves it as it opened. No key is held back, and Escape and a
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

const dialog = ref<HTMLDialogElement | null>(null)
const title = ref<HTMLElement | null>(null)
const titleId = useId()
const firstMoments = useFirstMoments()
provide(DIALOG, { titleId, title, held: toRef(props, 'held'), close })

function close() {
  if (!props.held) dialog.value?.close()
}

function show(open: boolean) {
  const element = dialog.value
  if (!element || element.open === open) return
  if (!open) return element.close()
  element.showModal()
  firstMoments.begin()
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

// Whether the press now on its way began on the scrim. The guard of the first
// moments, bound before these, has prevented the click of one that it refused.
let isFromScrim = false
function pressed(event: PointerEvent) {
  isFromScrim = onScrim(event)
}
function clicked(event: MouseEvent) {
  if (props.scrimCloses && !event.defaultPrevented && isFromScrim && onScrim(event)) close()
  isFromScrim = false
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
    v-bind="firstMoments.guard"
    @pointerdown.capture="pressed"
    @click.capture="clicked"
  >
    <slot v-if="props.open" />
  </dialog>
</template>
