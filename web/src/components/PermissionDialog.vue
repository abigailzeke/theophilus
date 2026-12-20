<script setup lang="ts">
// PermissionDialog: the waiting permission request, over every screen, in
// the browser's own modal dialog, opened from the App's root. The browser
// dims what is behind it (the backdrop) and blocks every tap, click,
// scroll and key outside it. It keeps the focus inside, so no screen of
// the App needs to know that a request is waiting. It is open while a
// request waits. When it closes, the browser returns the focus to where it was,
// such as MessageComposer, with its text and caret. Requests that wait one
// after another are shown in the same dialog, which stays open, backdrop
// and all, while its content changes. The App keeps its own account of
// where the focus was as the dialog opens: where a browser leaves it on
// the page once the dialog has closed, the App gives it back there.
//
// Only an answer, given here or on another device, or the request's end
// closes it. closedby="none" refuses Escape and a press outside it, and
// the cancel event is prevented for browsers that do not support closedby.
// If a browser closes it anyway, it reopens at once while the request
// waits, marked as a reopen, for which it plays no fade or rise, so nothing
// flashes.
//
// As A draws it: on a phone, a sheet from the bottom edge, the window's
// width; from 48 rem, a dialog of A's width centred both ways; the theme's
// scrim behind it. It rises as it fades in over the theme's slow time, and
// with reduced motion only fades, over its fast one. The dialog takes the
// focus and draws no ring for it: the rings are its answers'.
//
// Each request puts the focus on the dialog itself, never on an answer, so
// Enter or Space answers nothing until the user moves to one. Screen
// readers announce the request as the focus arrives: the dialog is an
// alertdialog, labelled by the request's headline and described by the
// thing it acts on. When the focus is already on the dialog as the next
// request replaces the last, moving it there announces nothing, so the new
// headline goes to a polite live region.
import { nextTick, onMounted, ref, watch } from 'vue'
import type { Answer } from '../lib/api'
import { plain } from '../lib/grants'
import { describe, HEADLINE_ID, THING_ID } from '../lib/requests'
import type { Shown } from '../lib/store'
import { W } from '../lib/words'
import PermissionRequest from './PermissionRequest.vue'

// The browser's modal dialog sits in the middle of the window by its own
// styles: on a phone it is moved to the bottom edge, and given the
// window's width; the request inside bounds its own height and scrolls.
// It transitions nothing: the time its entrance takes is its animation's.
const PLACE = 'inset-x-0 top-auto bottom-0 m-0 w-full max-w-full max-h-none overflow-visible bg-transparent outline-none transition-none backdrop:bg-scrim md:inset-0 md:m-auto md:h-fit md:w-dialog md:max-w-[calc(100%-var(--spacing)*16)]'
const ENTER = 'open:animate-in open:fade-in open:duration-slow open:ease-enter motion-safe:open:slide-in-from-bottom-3 motion-reduce:open:duration-fast backdrop:animate-in backdrop:fade-in backdrop:duration-slow backdrop:ease-enter motion-reduce:backdrop:duration-fast'
const REENTER = 'animate-none backdrop:animate-none'

const props = defineProps<{ shown: Shown | null; more: number; agent: string; now: number }>()
const emit = defineEmits<{ answer: [answer: Answer] }>()

const dialog = ref<HTMLDialogElement | null>(null)
const said = ref('')
// True after the browser closed the dialog while its request waited,
// until it closes because none waits.
const reopened = ref(false)
// The element that held the focus as the dialog opened, outside it.
let before: HTMLElement | null = null

// Shows the request, as it arrives or as the next replaces it.
function present(next: boolean) {
  const element = dialog.value
  if (!element || !props.shown) return
  if (!element.open) {
    const focused = document.activeElement
    if (focused instanceof HTMLElement && focused !== document.body && !element.contains(focused)) before = focused
    element.showModal()
  }
  said.value = ''
  if (next && document.activeElement === element) {
    const headline = `${props.agent} ${W.request.asks} ${plain(describe(props.shown.request).asks)}.`
    void nextTick(() => (said.value = headline))
  } else element.focus()
}

watch(
  () => props.shown?.request.id ?? null,
  (id, earlier) => {
    if (id === null) {
      reopened.value = false
      dialog.value?.close()
      giveFocusBack()
    } else present(earlier !== null)
  },
  { flush: 'post' },
)
onMounted(() => present(false))

// Once the dialog has closed for good: where the browser has given the
// focus back, nothing; where it has left it on the page, the App gives it
// to the element that held it, if that is still on the page.
function giveFocusBack() {
  const kept = before
  before = null
  if (document.activeElement === document.body && kept?.isConnected) kept.focus({ preventScroll: true })
}

// The browser closed the dialog while the request still waits: reopen it
// at once, marked as a reopen. The mark is set in the same task as the
// reopen, before the browser draws the dialog again.
function closed() {
  if (!props.shown) return
  reopened.value = true
  present(false)
}
</script>

<template>
  <dialog
    ref="dialog"
    data-testid="request-dialog"
    :class="[PLACE, reopened ? REENTER : ENTER]"
    closedby="none"
    tabindex="-1"
    role="alertdialog"
    :aria-labelledby="HEADLINE_ID"
    :aria-describedby="THING_ID"
    @cancel.prevent
    @close="closed"
  >
    <PermissionRequest
      v-if="shown"
      :key="shown.request.id"
      :shown="shown"
      :more="more"
      :agent="agent"
      :now="now"
      @answer="(given) => emit('answer', given)"
    />
    <p class="sr-only" aria-live="polite">{{ said }}</p>
  </dialog>
</template>
