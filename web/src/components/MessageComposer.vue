<script setup lang="ts">
// MessageComposer: the message box, as one card. The textarea spans the
// card's width and grows with its text. Under it, a row holds the default
// slot's content (ConversationFacts, from App.vue), which is given the
// card, then Send: a round button with an arrow, named by its text. On a
// device with a keyboard and a pointer, Enter sends and Shift+Enter starts
// a new line; on a phone, the return key starts a new line. The
// placeholder names the agent on one line, cut with an ellipsis when the
// name is long. fill() puts a suggested answer in the box and never sends
// it.
//
// The box is sized by layout, not by script. A hidden copy of its text
// shares its grid cell and sets the cell's height, and the box fills the
// cell, so the box never collapses between keys.
import { ArrowUpIcon } from '@lucide/vue'
import { computed, nextTick, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { store } from '../app'
import { W } from '../lib/words'

const props = withDefaults(defineProps<{ agent?: string }>(), { agent: '' })

// What decides where the text breaks into lines and how tall it is, the
// same on the box and on its copy: a text field's words, and the box at
// most 35% of the App's height.
const LINES =
  'col-start-1 row-start-1 min-h-target max-h-[calc(var(--app-height,100dvh)*0.35)] min-w-0 px-4 pt-3 pb-1 text-field leading-6 whitespace-pre-wrap wrap-break-word'
const BOX = [LINES, 'resize-none overflow-y-auto bg-transparent outline-none placeholder:truncate placeholder:text-muted-foreground placeholder-shown:truncate']
// A new line at the end of the text makes a line in the box, but in the
// copy only when something follows it: the space after it is that.
const COPY = [LINES, "invisible overflow-hidden after:content-['_']"]

const text = ref('')
const box = ref<HTMLTextAreaElement | null>(null)
const card = ref<HTMLElement | null>(null)
const canSend = computed(() => text.value.trim() !== '' && !store.state.streaming)

// Takes the box's text on every input event. v-model would wait for the
// end of an IME composition, as a phone keyboard or dictation holds a
// word, and the hidden copy would lag behind the box.
function take(event: Event) {
  text.value = (event.target as HTMLTextAreaElement).value
}

// Puts a suggested answer in the box, with the caret at its end, and
// sends nothing. It replaces the box's text when that is empty or another
// suggested answer, and is appended otherwise, so nothing the user wrote
// is lost.
function fill(words: string) {
  const held = text.value.trim()
  text.value = !held || (W.suggest.answers as readonly string[]).includes(held) ? words : `${text.value.trimEnd()} ${words}`
  void nextTick(() => {
    const element = box.value
    if (!element) return
    element.focus({ preventScroll: true })
    element.setSelectionRange(element.value.length, element.value.length)
  })
}
defineExpose({ fill })

// Saves the caret or selection when the box loses the focus, and restores
// it when the box regains it. A press elsewhere moves the page's
// selection, so a box refocused by script would otherwise have its caret
// at the start. A press in the box still places the caret where pressed,
// since the browser places it after the focus arrives.
let place: { start: number; end: number; direction: 'forward' | 'backward' | 'none' } | null = null
function keepPlace() {
  const element = box.value
  if (element) place = { start: element.selectionStart, end: element.selectionEnd, direction: element.selectionDirection }
}
function givePlace() {
  const element = box.value
  if (element && place) element.setSelectionRange(place.start, place.end, place.direction)
}

// The card acts as one field: a press on it outside the text and Send
// puts the caret at the end of the text. A press that begins in the text
// or on Send belongs to them, so a drag that selects text and ends
// elsewhere on the card keeps its selection.
const own = (target: EventTarget | null) => target instanceof Element && target.closest('textarea, button') !== null
let pressedOwn = false
function pressCard(event: MouseEvent) {
  pressedOwn = own(event.target)
  // Keep the focus where it is between the press and the click, so the box
  // does not lose it.
  if (!pressedOwn) event.preventDefault()
}
function tapCard(event: MouseEvent) {
  const began = pressedOwn
  pressedOwn = false
  if (began || own(event.target)) return
  const element = box.value
  if (!element) return
  element.focus({ preventScroll: true })
  element.setSelectionRange(element.value.length, element.value.length)
}

function submit() {
  if (!canSend.value) return
  store.send(text.value)
  text.value = ''
}

function onKey(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
  event.preventDefault()
  submit()
}
</script>

<template>
  <form data-testid="composer" class="w-full pb-2 font-sans md:pb-5" @submit.prevent="submit">
    <label class="sr-only" for="composer-text">{{ W.composer.label }}</label>
    <div
      ref="card"
      data-testid="composer-card"
      class="mx-auto flex w-full max-w-column cursor-text flex-col rounded-composer border border-input bg-card text-card-foreground shadow-composer transition-colors duration-base ease-standard has-[textarea:focus]:border-muted-foreground motion-reduce:transition-none"
      @mousedown="pressCard"
      @click="tapCard"
    >
      <div class="grid grid-cols-1">
        <textarea
          id="composer-text"
          ref="box"
          data-testid="composer-text"
          :value="text"
          :class="BOX"
          rows="1"
          :placeholder="W.composer.placeholder(props.agent)"
          enterkeyhint="enter"
          autocomplete="off"
          @input="take"
          @keydown="onKey"
          @blur="keepPlace"
          @focus="givePlace"
        ></textarea>
        <div data-testid="composer-copy" :class="COPY" aria-hidden="true">{{ text }}</div>
      </div>
      <!-- The room under the row keeps its buttons more than a fingertip's
           reach from the card's edge: a browser gives a tap within about ten
           points of a button to the button, and a tap on the card's padding
           there is the box's. -->
      <div data-testid="composer-row" class="flex items-center gap-1 px-1 pb-3">
        <slot :card="card" />
        <Button type="submit" size="round" data-testid="composer-send" class="ml-auto" :title="W.composer.send" :disabled="!canSend">
          <ArrowUpIcon :stroke-width="1.75" />
          <span class="sr-only">{{ W.composer.send }}</span>
        </Button>
      </div>
    </div>
  </form>
</template>
