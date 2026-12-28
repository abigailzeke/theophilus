<script setup lang="ts">
// GrowField: a field of the message box that grows with its text: the
// message's own, or that of an answer. It spans the width it is given, is at
// most 35% of the App's height, or as tall as its caller has room for
// (--field-most), and scrolls past that. Its class goes to its place in the
// box, and whatever else its caller gives it to the field itself, its name and
// its placeholder among them, which has one line, cut with an ellipsis, and is
// drawn as the quiet words on the box's glass are.
// toPlace() gives it the focus with the caret where the user left it, or, where
// its caller has put other words there since, at their end; and toEnd() with the
// caret at its end.
//
// The field is sized by layout, not by script. A hidden copy of its text
// shares its grid cell and sets the cell's height, and the field fills the
// cell, so the field never collapses between keys.
import { ref, watch, type HTMLAttributes } from 'vue'

defineOptions({ inheritAttrs: false })
const props = defineProps<{ class?: HTMLAttributes['class'] }>()
const text = defineModel<string>({ default: '' })

// What decides where the text breaks into lines and how tall it is, the
// same on the field and on its copy.
const LINES =
  'col-start-1 row-start-1 min-h-target max-h-[min(var(--app-height,100dvh)*0.35,var(--field-most,100dvh))] min-w-0 px-4 pt-3 pb-1 text-field leading-6 whitespace-pre-wrap wrap-break-word'
const FIELD = [LINES, 'resize-none overflow-y-auto bg-transparent outline-none placeholder:truncate placeholder:text-glass-quiet placeholder-shown:truncate']
// A new line at the end of the text makes a line in the field, but in the
// copy only when something follows it: the space after it is that.
const COPY = [LINES, "invisible overflow-hidden after:content-['_']"]

const field = ref<HTMLTextAreaElement | null>(null)

// Takes the field's text on every input event. v-model would wait for the
// end of an IME composition, as a phone keyboard or dictation holds a
// word, and the hidden copy would lag behind the field.
function take(event: Event) {
  text.value = (event.target as HTMLTextAreaElement).value
}

// The place of the caret, or of what is selected, for a field that has not the
// focus: saved when the field loses it, and restored when the field regains
// it. A press elsewhere moves the page's selection, so a field refocused by
// script would otherwise have its caret at the start. A press in the field
// still places the caret where pressed, since the browser places it after the
// focus arrives. While the field has the focus none is held here, since the
// field's own caret is where the user moved it last: so one that loses the
// focus without a word of it, as one that is no longer drawn may, has it there
// still.
let place: { start: number; end: number; direction: 'forward' | 'backward' | 'none' } | null = null
function keepPlace() {
  const element = field.value
  if (element) place = { start: element.selectionStart, end: element.selectionEnd, direction: element.selectionDirection }
}
function givePlace() {
  if (place) field.value?.setSelectionRange(place.start, place.end, place.direction)
  place = null
}
// Words that the user did not type: the caller's own, with the caret to come
// after them. A field that has the focus has it there by itself.
watch(
  text,
  (words) => {
    if (words !== field.value?.value && document.activeElement !== field.value) place = { start: words.length, end: words.length, direction: 'none' }
  },
  { immediate: true },
)

const toPlace = () => field.value?.focus({ preventScroll: true })
function toEnd() {
  toPlace()
  field.value?.setSelectionRange(text.value.length, text.value.length)
}
defineExpose({ toPlace, toEnd })
</script>

<template>
  <div data-testid="grow-field" class="grid min-w-0 grid-cols-1" :class="props.class">
    <textarea
      v-bind="$attrs"
      ref="field"
      :value="text"
      :class="FIELD"
      rows="1"
      enterkeyhint="enter"
      autocomplete="off"
      @input="take"
      @blur="keepPlace"
      @focus="givePlace"
    ></textarea>
    <div data-testid="grow-field-copy" :class="COPY" aria-hidden="true">{{ text }}</div>
  </div>
</template>
