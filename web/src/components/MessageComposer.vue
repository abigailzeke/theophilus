<script setup lang="ts">
// MessageComposer: the message box, as one card, a pane of the kit's glass that
// the conversation passes beneath. The message's own field spans the card's width
// and grows with its text (GrowField). Above it stands what the message quotes
// (QuotedItem), each thing over a field for its answer where it asks something,
// and above that the tray of the files chosen for the message (FileTray). Under
// the field, a row holds the control that chooses files, a round button with a
// plus; the one that opens the dashboard (DashboardButton), which says how many
// things wait there, by `waiting`, and whose press is said by `openDashboard`;
// the default slot's content (ConversationFacts, from App.vue), which is given
// the card; then Send, or Stop in its place (SendOrStop). Send
// is held until every file has arrived, and while there is no text, no answer
// and no file. On a device with a keyboard and a pointer, Enter sends from any
// of the fields and Shift+Enter starts a new line; on a phone, the return key
// starts a new line. The placeholder names the agent on one line. fill() puts a
// suggested first answer in the message's own field and never sends it.
//
// While a reply can be stopped, whichever device sent its message, the control
// is Stop, and only sending waits: the next message is written meanwhile, with
// its files and what it quotes, and Enter then neither sends nor stops anything.
// Which reply that is, is the store's to say.
//
// What went wrong is said on a red band (BoxAlert), where what it is about
// stands: of the files in their tray, under them, and of what is quoted over all
// of that. What went wrong with the box itself stands under all that is quoted,
// right over the message's own field, so that the row never moves for it: a reply
// that was not stopped, and under that a model that was not saved, each on a band
// of its own. Why is the store's to say, and each comes into view as it is said,
// as far as the line with the caret leaves it the room.
//
// What is quoted is held by the store (lib/quoted.ts), and is quoted elsewhere.
// Where all of it asks something, and the user has written nothing of the
// message's own, that field gives way, so that one question has one field; but
// never from under the caret: a user who empties it writes on in it, and it
// goes once the caret is in another. The field that is written in next, by
// toField(), is the message's own, or, where that has given way, the last thing
// quoted's; and toAnswer() gives the caret to the answer of one thing. Whoever
// leads the user back to the box asks for toField() too: a field that has the
// caret then keeps it, and else the one that the user left has it again. The
// caret stands where the user left it in a field, and at the field's end only
// after words that were put there for the user, or by a press on the card.
//
// A thing that is taken out leaves what the user wrote under it in the message's
// own field, after what stands there, and is said (`takenOut`), since what stood
// over the box and over it comes down under the finger, with the row, which
// stays where it was. A file that one is about opens in the App's viewer or
// reader (`view`, and `read`, with whose file it is, for the way back to it by
// toFile()).
//
// The row is whole on the screen whatever stands over it: the card is at most
// as tall as the App's foot, and all else in it, the tray among it, scrolls as
// one where there is not the room. In that, what is quoted scrolls by itself
// where it would leave no room for the App's top and a line of the
// conversation, or, over a phone's keyboard, where it would take more than half
// of what is seen. The field that has the caret stays in view as the room
// changes and as it grows, an answer with the end of its question above it.
//
// Files come by the one file input, which takes several of any type, by a
// paste of files into any of the fields and by a drop on the box, as by a drop
// on the conversation (ConversationView). A message the server could not take
// for a file it no longer had comes back here: its words, before any typed
// since, its quotes among those that stand here, and its files in the tray. The
// last item removed from the tray by the keyboard gives the focus to the
// control that attaches files.
import { PlusIcon } from '@lucide/vue'
import { unrefElement, useResizeObserver } from '@vueuse/core'
import { computed, nextTick, ref, shallowRef, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { GlassPane } from '@/components/ui/glass'
import { store } from '../app'
import type { AttachedFile } from '../lib/files'
import { isSameThing, type Quoted, type QuotedId } from '../lib/quoted'
import { W } from '../lib/words'
import BoxAlert from './BoxAlert.vue'
import DashboardButton from './DashboardButton.vue'
import FileTray from './FileTray.vue'
import GrowField from './GrowField.vue'
import QuotedItem from './QuotedItem.vue'
import SendOrStop from './SendOrStop.vue'

withDefaults(defineProps<{ agent?: string; waiting?: number }>(), { agent: '', waiting: 0 })
const emit = defineEmits<{ openDashboard: []; takenOut: [stayed: HTMLElement]; view: [file: AttachedFile]; read: [file: AttachedFile, of: QuotedId] }>()

const text = ref('')
const pane = useTemplateRef<InstanceType<typeof GlassPane>>('pane')
const card = computed(() => (pane.value?.$el as HTMLElement | undefined) ?? null)
const chooser = ref<HTMLInputElement | null>(null)
const tray = store.tray
const quoted = store.quoted
const replying = computed(() => store.stoppable() !== null)
const canSend = computed(() => !store.state.streaming && !replying.value && (text.value.trim() !== '' || quoted.hasAnswer() || tray.state.items.length > 0) && tray.arrived())

// The file input, never in the way: the control opens it, and what it
// gives goes to the tray, the input emptied so that the same file can be
// chosen again.
function choose() {
  chooser.value?.click()
}
function chosen() {
  const given = [...(chooser.value?.files ?? [])]
  if (chooser.value) chooser.value.value = ''
  if (given.length) tray.add(given)
}

// Files pasted into a field go to the tray, and their names are not
// written in it; a paste of text alone is the field's own.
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

// The fields: the message's own; each thing that is quoted, as it is drawn, by
// its key; and the one that the caret is in, or was in last.
const OWN = 'composer-text'
const own = useTemplateRef<InstanceType<typeof GrowField>>('own')
const last = shallowRef<HTMLTextAreaElement | null>(null)
function arrived({ target }: FocusEvent) {
  if (target instanceof HTMLTextAreaElement) last.value = target
}
const hasOwn = computed(() => last.value?.id === OWN || text.value.trim() !== '' || !quoted.state.things.length || quoted.state.things.some(({ asks }) => asks === null))
const keyOf = ({ panel, number }: QuotedId) => `${panel} ${number}`
const drawn = new Map<string, InstanceType<typeof QuotedItem>>()
function kept(thing: QuotedId, item: InstanceType<typeof QuotedItem> | null) {
  if (item) drawn.set(keyOf(thing), item)
  else drawn.delete(keyOf(thing))
}
const itemOf = (thing: QuotedId | undefined) => thing && drawn.get(keyOf(thing))

// What scrolls in the card, which is all of it but the row, and in that what is
// quoted. The message's own field is the last thing there.
const above = useTemplateRef<HTMLElement>('above')
const scroller = useTemplateRef<HTMLElement>('scroller')
// What went wrong with the box itself, each by its handle.
const wrong = computed(() =>
  [{ name: 'composer-not-stopped', sentence: store.stopSentence() }, { name: 'model-sentence', sentence: store.state.modelSentence }].flatMap(({ name, sentence }) => (sentence ? [{ name, sentences: [sentence] }] : [])),
)
const bands = useTemplateRef<InstanceType<typeof BoxAlert>[]>('bands')
function keepInView() {
  drawn.forEach((item) => item.keepInView())
  // What went wrong too, the last to come last, as far as the field that has the
  // caret leaves it the room.
  bands.value?.forEach((band) => unrefElement(band)?.scrollIntoView?.({ block: 'nearest' }))
  const { activeElement: at } = document
  if (above.value && at?.id === OWN) above.value.scrollTop = above.value.scrollHeight
  else if (at instanceof HTMLTextAreaElement && above.value?.contains(at)) at.scrollIntoView?.({ block: 'nearest' })
}
useResizeObserver(() => [above.value, scroller.value, own.value?.$el], keepInView)

const row = useTemplateRef<HTMLElement>('row')

// Each once what is drawn has caught up with what is held.
const lead = (give: () => void) =>
  void nextTick(() => {
    give()
    keepInView()
  })
const next = () => own.value ?? itemOf(quoted.state.things.at(-1))
const toField = () => lead(() => next()?.toPlace())
const toFieldEnd = () => lead(() => next()?.toEnd())
function toAnswer(of: QuotedId) {
  const thing = quoted.state.things.find((each) => isSameThing(each, of))
  if (thing?.asks) lead(() => itemOf(thing)?.toPlace())
  else toField()
}
// By what it says, and not by the list itself, which is made anew as a reply
// begins and as one ends too: the box then stays where the user has scrolled it.
watch(() => JSON.stringify(wrong.value), () => void nextTick(keepInView))
const toFile = (of: QuotedId) => void nextTick(() => itemOf(of)?.toFile())

// What the user wrote under a thing that is taken out goes on in the message's
// own field, with the caret. Where that is nothing and it was taken out by a
// key, the focus goes to the next one's control, or the one's before it, or,
// with none left, to the message's own field.
function remove(thing: Quoted, byKey: boolean) {
  const at = quoted.state.things.indexOf(thing)
  const words = quoted.remove(thing)
  emit('takenOut', row.value!)
  if (words) {
    text.value = text.value.trim() ? `${text.value.trimEnd()}\n${words}` : words
    return toFieldEnd()
  }
  if (!byKey) return
  const beside = quoted.state.things[at] ?? quoted.state.things[at - 1]
  if (beside) void nextTick(() => itemOf(beside)?.toRemove())
  else toField()
}

// Puts a suggested answer in the message's own field, with the caret at its
// end, and sends nothing. It replaces the field's text when that is empty or
// another suggested answer, and is appended otherwise, so nothing the user
// wrote is lost.
function fill(words: string) {
  const held = text.value.trim()
  text.value = !held || (W.suggest.answers as readonly string[]).includes(held) ? words : `${text.value.trimEnd()} ${words}`
  toFieldEnd()
}
// For whoever leads the user back to the box. To give the focus to the field
// that has it changes nothing there.
function toFieldLeft() {
  if (last.value?.isConnected) lead(() => last.value?.focus({ preventScroll: true }))
  else toField()
}
defineExpose({ fill, toField: toFieldLeft, toAnswer, toFile })

// The most that the card has with something quoted. It leaves a line of the
// conversation under the App's top, unless that would take the room of the row, a
// line of an answer and the end of its question, for which 30 is enough; and it
// is never more than the foot has. Less the row, it is how much of what is
// quoted is seen at once, which each thing quoted goes by (--quoted-room).
const CARD =
  '[--card-most:min(var(--app-height,100dvh)-var(--top-height,0px)-max(0px,env(safe-area-inset-bottom)-var(--app-covered,0px))-var(--spacing)*3+1px,max(var(--spacing)*30,var(--app-height,100dvh)-var(--top-height,0px)-env(safe-area-inset-bottom)-var(--spacing)*16))] max-h-(--card-most) [--quoted-room:calc(var(--card-most)-var(--spacing-target)-var(--spacing))]'

// The card acts as one field: a press on it outside its fields, its
// controls and the tray puts the caret at the end of the field that is written
// in next. A press that begins in a field or on a control, a link among them,
// belongs to them, so a drag that selects text and ends elsewhere on the card
// keeps its selection; and one in the tray belongs to the tray, so that it
// opens no keyboard.
const trayed = useTemplateRef<InstanceType<typeof FileTray>>('trayed')
// The control that attaches files, which takes the focus when the last
// item is removed by the keyboard.
const attach = useTemplateRef<InstanceType<typeof Button>>('attach')
const isOf = (target: EventTarget | null) =>
  target instanceof Element && (target.closest('textarea, button, a') !== null || (trayed.value?.$el as Node | undefined)?.contains(target) === true)
let pressedOwn = false
function pressCard(event: MouseEvent) {
  pressedOwn = isOf(event.target)
  // Keep the focus where it is between the press and the click, so the
  // field does not lose it.
  if (!pressedOwn) event.preventDefault()
}
function tapCard(event: MouseEvent) {
  const began = pressedOwn
  pressedOwn = false
  if (!began && !isOf(event.target)) toFieldEnd()
}

// A field that goes with the message had the caret, which then goes to the one
// that is written in next.
function submit() {
  if (!canSend.value) return
  const wasWriting = document.activeElement instanceof HTMLTextAreaElement && card.value?.contains(document.activeElement)
  if (!store.send(text.value)) return
  text.value = ''
  void nextTick(() => {
    if (wasWriting && document.activeElement === document.body) toField()
  })
}

function onKey(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing || !(event.target instanceof HTMLTextAreaElement)) return
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
  event.preventDefault()
  submit()
}
</script>

<template>
  <form data-testid="composer" class="flex min-h-0 w-full flex-col pt-1 pb-2 font-sans md:pointer-fine:pb-5" @submit.prevent="submit" @dragover="dragging" @drop="dropped">
    <GlassPane
      ref="pane"
      data-testid="composer-card"
      class="pointer-events-auto mx-auto flex min-h-0 w-full max-w-column cursor-text flex-col rounded-composer"
      :class="quoted.state.things.length > 0 && CARD"
      @mousedown="pressCard"
      @click="tapCard"
      @focusin="arrived"
      @keydown="onKey"
      @paste="pasted"
    >
      <!-- What is kept from the eye in either scroller is placed in that one, and
           not past its end. -->
      <div ref="above" data-testid="composer-above" class="relative min-h-0 overflow-y-auto overscroll-contain rounded-t-composer">
        <FileTray ref="trayed" @emptied="unrefElement(attach)?.focus()" />
        <BoxAlert v-if="quoted.state.sentences.length" data-testid="quoted-sentences" class="mx-2 mt-2 w-auto" :sentences="quoted.state.sentences" />
        <div v-if="quoted.state.things.length" ref="scroller" data-testid="composer-quoted" class="relative max-h-[max(var(--app-height,100dvh)*0.5,var(--app-height,100dvh)-17rem)] overflow-y-auto">
          <QuotedItem
            v-for="thing in quoted.state.things"
            :key="keyOf(thing)"
            :ref="(item) => kept(thing, item as InstanceType<typeof QuotedItem> | null)"
            :item="thing"
            :agent="agent"
            @answer="(words) => quoted.answer(thing, words)"
            @accept="quoted.accept(thing)"
            @remove="(byKey) => remove(thing, byKey)"
            @view="(file) => emit('view', file)"
            @read="(file) => emit('read', file, thing)"
            @unopened="(is) => quoted.say(is ? W.files.notOpened(thing.file!.name) : null)"
          />
        </div>
        <!-- Each stands clear of the dashboard's badge, which begins over the row: by its
             scroll margin where it is scrolled into view, and by a margin where it is
             the last, with no field under it. -->
        <BoxAlert v-for="{ name, sentences } in wrong" :key="name" ref="bands" :data-testid="name" class="mx-2 mt-2 w-auto scroll-mb-1 last:mb-1" :sentences="sentences" />
        <template v-if="hasOwn">
          <label class="sr-only" :for="OWN">{{ W.composer.label }}</label>
          <GrowField :id="OWN" ref="own" v-model="text" data-testid="composer-text" :placeholder="W.composer.placeholder(agent)" />
        </template>
      </div>
      <div ref="row" data-testid="composer-row" class="flex shrink-0 items-center px-1 pb-1">
        <input ref="chooser" data-testid="composer-files" class="sr-only" type="file" multiple tabindex="-1" aria-hidden="true" @change="chosen" />
        <Button ref="attach" data-testid="composer-attach" variant="glass" size="round" type="button" :title="W.composer.attach" @click="choose">
          <PlusIcon class="size-mark" />
          <span class="sr-only">{{ W.composer.attach }}</span>
        </Button>
        <DashboardButton id="open-dashboard" :waiting="waiting" @click="emit('openDashboard')" />
        <slot :card="card" />
        <SendOrStop class="ml-auto" :can-send="canSend" :replying="replying" :stopping="store.stopping() !== null" @stop="store.stop()" />
      </div>
    </GlassPane>
  </form>
</template>
