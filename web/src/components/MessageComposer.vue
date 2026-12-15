<script setup lang="ts">
// MessageComposer: the message box, as one card. The textarea spans the
// card's width and grows with its text. Under it, a row holds the default
// slot's content (ConversationFacts, from App.vue), then Send: a round
// button with an arrow, named by its text. On a device with a keyboard and
// a pointer, Enter sends and Shift+Enter starts a new line; on a phone, the
// return key starts a new line. The placeholder names the agent on one
// line, and the stylesheet cuts a long name with an ellipsis. fill() puts
// a suggested answer in the box and never sends it.
//
// The box is sized by layout, not by script. A hidden copy of its text
// shares its grid cell and sets the cell's height, and the box fills the
// cell, so the box never collapses between keys.
import { computed, nextTick, ref } from 'vue'
import { store } from '../app'
import { W } from '../lib/words'

const props = withDefaults(defineProps<{ agent?: string }>(), { agent: '' })

const text = ref('')
const box = ref<HTMLTextAreaElement | null>(null)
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
  <form class="composer" @submit.prevent="submit">
    <label class="visually-hidden" for="composer-text">{{ W.composer.label }}</label>
    <div class="composer-card" @mousedown="pressCard" @click="tapCard">
      <div class="composer-field">
        <textarea
          id="composer-text"
          ref="box"
          :value="text"
          class="composer-text"
          rows="1"
          :placeholder="W.composer.placeholder(props.agent)"
          enterkeyhint="enter"
          autocomplete="off"
          @input="take"
          @keydown="onKey"
          @blur="keepPlace"
          @focus="givePlace"
        ></textarea>
        <div class="composer-copy" aria-hidden="true">{{ text }}</div>
      </div>
      <div class="composer-row">
        <slot />
        <button class="button round primary composer-send" type="submit" :title="W.composer.send" :disabled="!canSend">
          <svg class="round-icon" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
            <path d="M12 18.5 V5.5 M6.5 11 L12 5.5 L17.5 11" />
          </svg>
          <span class="visually-hidden">{{ W.composer.send }}</span>
        </button>
      </div>
    </div>
  </form>
</template>
