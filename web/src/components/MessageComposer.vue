<script setup lang="ts">
// MessageComposer: the message box, as one card. The textarea spans the
// card's width and grows with its text. Above it, the tray holds the files
// chosen for the message (FileTray). Under it, a row holds the control
// that chooses files, a round button with a plus; the one that opens the
// dashboard (DashboardButton), which says how many things wait there, by
// `waiting`, and whose press is said by `openDashboard`; the default slot's
// content (ConversationFacts, from App.vue), which is given the card; then
// Send: a round button with an arrow, named by its text. Send is held
// until every file has arrived, and while there is neither text nor a
// file. On a device with a keyboard and a pointer, Enter sends and
// Shift+Enter starts a new line; on a phone, the return key starts a new
// line. The placeholder names the agent on one line, cut with an ellipsis
// when the name is long. fill() puts a suggested answer in the box and
// never sends it.
//
// Files come by the one file input, which takes several of any type, by a
// paste of files into the box and by a drop on it, as by a drop on the
// conversation (ConversationView). A message the server could not take for
// a file it no longer had comes back here: its words, before any typed
// since, and its files in the tray. The last item removed from the tray by
// the keyboard gives the focus to the control that attaches files.
//
// The box is sized by layout, not by script. A hidden copy of its text
// shares its grid cell and sets the cell's height, and the box fills the
// cell, so the box never collapses between keys.
import { ArrowUpIcon, PlusIcon } from '@lucide/vue'
import { unrefElement } from '@vueuse/core'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { store } from '../app'
import { W } from '../lib/words'
import DashboardButton from './DashboardButton.vue'
import FileTray from './FileTray.vue'

const props = withDefaults(defineProps<{ agent?: string; waiting?: number }>(), { agent: '', waiting: 0 })
const emit = defineEmits<{ openDashboard: [] }>()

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
const field = ref<HTMLInputElement | null>(null)
const tray = store.tray
const canSend = computed(() => !store.state.streaming && (text.value.trim() !== '' || tray.state.items.length > 0) && tray.arrived())

// The file input, never in the way: the control opens it, and what it
// gives goes to the tray, the input emptied so that the same file can be
// chosen again.
function choose() {
  field.value?.click()
}
function chosen() {
  const given = [...(field.value?.files ?? [])]
  if (field.value) field.value.value = ''
  if (given.length) tray.add(given)
}

// Files pasted into the box go to the tray, and their names are not
// written in it; a paste of text alone is the box's own.
function pasted(event: ClipboardEvent) {
  const given = [...(event.clipboardData?.files ?? [])]
  if (!given.length) return
  event.preventDefault()
  tray.add(given)
}

// Files dragged over the card are taken, as by the conversation.
function dragging(event: DragEvent) {
  if (!event.dataTransfer?.types.includes('Files')) return
  event.preventDefault()
  event.dataTransfer.dropEffect = 'copy'
}
function dropped(event: DragEvent) {
  const given = [...(event.dataTransfer?.files ?? [])]
  if (!given.length) return
  event.preventDefault()
  tray.add(given)
}

// A message given back: its words before what was typed since.
watch(
  () => tray.state.back !== null,
  (given) => {
    if (!given) return
    const words = tray.takeBack() ?? ''
    text.value = text.value.trim() && words ? `${words}\n${text.value}` : words || text.value
  },
  { immediate: true },
)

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

// The card acts as one field: a press on it outside the text, its
// controls and the tray puts the caret at the end of the text. A press
// that begins in the text or on a control belongs to them, so a drag that
// selects text and ends elsewhere on the card keeps its selection; and one
// in the tray belongs to the tray, so that it opens no keyboard.
const trayed = useTemplateRef<InstanceType<typeof FileTray>>('trayed')
// The control that attaches files, which takes the focus when the last
// item is removed by the keyboard.
const attach = useTemplateRef<InstanceType<typeof Button>>('attach')
const own = (target: EventTarget | null) =>
  target instanceof Element && (target.closest('textarea, button') !== null || (trayed.value?.$el as Node | undefined)?.contains(target) === true)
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
  if (store.send(text.value)) text.value = ''
}

function onKey(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
  event.preventDefault()
  submit()
}
</script>

<template>
  <form data-testid="composer" class="w-full pt-1 pb-2 font-sans md:pointer-fine:pb-5" @submit.prevent="submit" @dragover="dragging" @drop="dropped">
    <label class="sr-only" for="composer-text">{{ W.composer.label }}</label>
    <div
      ref="card"
      data-testid="composer-card"
      class="mx-auto flex w-full max-w-column cursor-text flex-col rounded-composer border border-input bg-card text-card-foreground shadow-composer transition-colors duration-base ease-standard has-[textarea:focus]:border-muted-foreground motion-reduce:transition-none"
      @mousedown="pressCard"
      @click="tapCard"
    >
      <FileTray ref="trayed" @emptied="unrefElement(attach)?.focus()" />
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
          @paste="pasted"
        ></textarea>
        <div data-testid="composer-copy" :class="COPY" aria-hidden="true">{{ text }}</div>
      </div>
      <div data-testid="composer-row" class="flex items-center gap-1 px-1 pb-1">
        <input ref="field" data-testid="composer-files" class="sr-only" type="file" multiple tabindex="-1" aria-hidden="true" @change="chosen" />
        <Button ref="attach" data-testid="composer-attach" variant="outline" size="round" type="button" :title="W.composer.attach" @click="choose">
          <PlusIcon />
          <span class="sr-only">{{ W.composer.attach }}</span>
        </Button>
        <DashboardButton id="open-dashboard" :waiting="waiting" @click="emit('openDashboard')" />
        <slot :card="card" />
        <Button type="submit" size="round" data-testid="composer-send" class="ml-auto" :title="W.composer.send" :disabled="!canSend">
          <ArrowUpIcon />
          <span class="sr-only">{{ W.composer.send }}</span>
        </Button>
      </div>
    </div>
  </form>
</template>
