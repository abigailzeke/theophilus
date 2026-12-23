<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { onMounted, provide, ref, useId, watch } from 'vue'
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
// and it says so by `update:open`. It listens for its close alone: a file
// field inside it sends a `cancel` of its own when its picker is
// dismissed, which rises through it.
const props = defineProps<{
  open: boolean
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ 'update:open': [open: boolean] }>()

const dialog = ref<HTMLDialogElement | null>(null)
const title = ref<HTMLElement | null>(null)
const titleId = useId()
provide(DIALOG, { titleId, title, close: () => dialog.value?.close() })

function show(open: boolean) {
  const element = dialog.value
  if (!element || element.open === open) return
  if (!open) return element.close()
  element.showModal()
  title.value?.focus({ preventScroll: true })
}
watch(() => props.open, show, { flush: 'post' })
onMounted(() => show(props.open))
</script>

<template>
  <dialog
    ref="dialog"
    data-slot="dialog"
    :aria-labelledby="titleId"
    :class="cn(dialogEntrance, 'top-[env(safe-area-inset-top)] right-[max(--spacing(4),env(safe-area-inset-right))] bottom-[env(safe-area-inset-bottom)] left-[max(--spacing(4),env(safe-area-inset-left))] m-auto h-fit max-h-[calc(100dvh-env(safe-area-inset-top)-env(safe-area-inset-bottom)-var(--spacing)*8)] w-auto max-w-dialog flex-col overflow-hidden rounded-dialog bg-popover text-popover-foreground shadow-dialog outline-none transition-none backdrop:bg-scrim open:flex', props.class)"
    @close="emit('update:open', false)"
  >
    <slot v-if="props.open" />
  </dialog>
</template>
