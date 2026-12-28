<script setup lang="ts">
// App: the App's single page. A view is a state, never a path: the names
// form, the conversation, Settings, the log (whole or for one message),
// the reader (ReaderView), which draws a Markdown or text file of the
// conversation whole, the Files view (FilesView), which lists the files
// the agent has written under outputs/ in the Workspace, or the dashboard
// (DashboardView).
// - The conversation's top is ConversationTop: the agent, the memory line
//   with "Update now", a folder that opens the Files view, and a gear that
//   opens Settings, which also holds the context usage and the log.
// - The model is shown in the MessageComposer row, by ConversationFacts, and
//   beside it the control that opens the dashboard, with how many things wait
//   for the user there, by the App's one dashboard (src/dashboard.ts).
// - The log goes back to where it was opened from: Settings or the
//   conversation.
// - While it is asked, the "Update now" confirmation (UpdateQuestion)
//   replaces MessageComposer, and stands in its place alone.
// - The waiting permission request is shown by PermissionDialog, over
//   whatever view is shown; no view knows of it.
// - A picture, of the conversation or of any file listed or quoted, opens full
//   screen in PictureViewer, over the App and over an opened panel of the
//   dashboard, which stays open, until it is closed, and then says itself what
//   has the focus, since the picture's row may have gone from it meanwhile.
// - The agent at the top opens AgentDialog, the agent's photo and what
//   changes it, over the conversation, until it is closed.
// - The reader opens from a document's card, and its top holds the way
//   back and, where the reading says (lib/reader.ts), the share control
//   (ReaderShare). The way back, and Escape, return to the conversation
//   where it stood, with the focus on the card, and the reader lets go of
//   the file. Opened from the file of a question quoted in the message box,
//   it leads back to that file there, and from a file in an opened panel of the
//   dashboard to that panel, open again where it stood, which the dashboard's
//   view says as the file is opened and is given back. Nothing here holds a
//   reading's bytes or text: the top asks only where the control stands, and
//   the control reads the bytes at the press.
// - The Files view's list is held here (lib/outputs.ts), read as the view
//   opens and again at each notice that the files may have changed, through
//   the API's reads alone. A file of it opens as a card's does, in the viewer
//   or the reader, or by a share or a new tab; from the reader, the way
//   back, and Escape, return to the view where it stood, with the focus on
//   the file's row; and from the view itself, to the conversation, with
//   the focus on the folder control, the list let go.
// - The dashboard has a place in the top for a row of its own, and what that
//   holds is the view's to know. It leads to the conversation, with the focus
//   on the control that opened it, or, from a question that was pressed there,
//   with the caret in its answer in the message box. The conversation stays on
//   the page beneath it, not drawn, and beneath the reader where that was opened
//   from it, and so is where the user left it. What passes beneath the top there
//   gives way into the light the view stands in.
// - The way back of every other view is one circle in the top, with an arrow
//   alone, named by where it leads.
// - As the dashboard comes, as any view is left by its way back, or by Escape,
//   which leads back from the reader, the Files view and the dashboard alone, and
//   as a question is taken out of the message box, by which what stood above it
//   comes down, the frame takes no press in its first moments
//   (ui/first-moments), so that the second tap of a double tap presses nothing
//   of what came under the finger, the way back of the view that came among it.
//   What stays where it was as a question is taken out, which the box says,
//   takes every press.
// - Files dropped anywhere outside the conversation and the box are
//   refused, and never opened by the browser in the App's place
//   (lib/drop.ts).
// - Each view's scroller passes under the top (UNDER_TOP) and is seen
//   passing, less the higher it is: the top's ground is the kit's
//   ScrollEdge, a fade from the page's own ground, whole at the top's upper
//   edge, to nothing at its foot, with no line at either. From an iPhone's
//   home screen the page is drawn beneath the phone's status area, and that
//   edge is the screen's own, behind the clock; below a status area that the
//   phone's system paints, the two are one surface. Every word and every
//   control of the top stands clear of the status area, on a ground of its
//   own over the fade, in the kit's Glass or in an Alert.
// - The top's sides are the views' own side margin, so that on a phone the
//   outer edge of whatever stands in it, a capsule, the way back or a band,
//   is in line with the messages' and with what the other views hold. A
//   phone of 320 points keeps less, since the memory's line needs the room;
//   and on a wide screen each view stands in a column that the top does not
//   follow.
// - The conversation passes under the foot too (UNDER_FOOT), by the top's own
//   rule turned over: its ground is the kit's ScrollEdge at the lower edge,
//   whole at the screen's own, or where a keyboard begins, to nothing at the
//   foot's upper side. The box in it, or the question in its place, takes a
//   press; round them the foot takes none, so that a press, a scroll or a
//   dropped file there is the conversation's. What is in view is what lies
//   between the top's lower edge and the foot's upper one, and never the
//   scroller's own box: the frame alone holds how high the two are.
// - The room that a phone's home indicator needs is kept by whatever stands
//   lowest in a view: the message box, or the question in its place, less
//   what an on-screen keyboard already covers there (--app-covered); and
//   each other view by itself, at the end of what it scrolls. In those the
//   foot, which holds the box, takes no room.
import { ChevronLeftIcon, CircleAlertIcon } from '@lucide/vue'
import { useEventListener, useResizeObserver } from '@vueuse/core'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useFirstMoments } from '@/components/ui/first-moments'
import { Glass } from '@/components/ui/glass'
import { ScrollEdge } from '@/components/ui/scroll-edge'
import { api, store } from './app'
import { dashboard } from './dashboard'
import type { Answer } from './lib/api'
import type { CardStanding, OpenedFrom } from './lib/conversation'
import type { AttachedFile } from './lib/files'
import type { About } from './lib/log'
import type { QuotedId } from './lib/quoted'
import { W } from './lib/words'
import { updateHeld } from './lib/top'
import { createFrameReader, takesText } from './lib/viewport'
import { useTabClearOfEdges } from './lib/clear-of-edges'
import { refuseStrayDrops } from './lib/drop'
import { createReader, shareStands } from './lib/reader'
import { createOutputs, type RowStanding } from './lib/outputs'
import type { PanelStanding } from './lib/panel-standing'
import AgentDialog from './components/AgentDialog.vue'
import ConversationFacts from './components/ConversationFacts.vue'
import ConversationTop from './components/ConversationTop.vue'
import ConversationView from './components/ConversationView.vue'
import DashboardView from './components/DashboardView.vue'
import FilesView from './components/FilesView.vue'
import LogScreen from './components/LogScreen.vue'
import MessageComposer from './components/MessageComposer.vue'
import NamesForm from './components/NamesForm.vue'
import PermissionDialog from './components/PermissionDialog.vue'
import PictureViewer from './components/PictureViewer.vue'
import ReaderShare from './components/ReaderShare.vue'
import ReaderView from './components/ReaderView.vue'
import SettingsPanel from './components/SettingsPanel.vue'
import UpdateQuestion from './components/UpdateQuestion.vue'

// How often, in milliseconds, to read the waiting permission requests
// while the App is in view.
const POLL = 3000

const state = store.state
const view = ref<'conversation' | 'settings' | 'log' | 'reader' | 'files' | 'dashboard'>('conversation')
// The message whose log is shown, or null for the whole log.
const about = ref<About | null>(null)
// The view the log was opened from; going back returns to it.
const logFrom = ref<'conversation' | 'settings'>('conversation')

// The message the log was opened from in the conversation. Going back
// brings it into view and focuses its control.
let cameFrom: OpenedFrom | null = null
const conversation = ref<InstanceType<typeof ConversationView> | null>(null)

const focusOn = (id: string | null) =>
  void nextTick(() => {
    if (id) document.getElementById(id)?.focus({ preventScroll: true })
  })

function openLog(message: About | null, from?: OpenedFrom) {
  if (from !== undefined) cameFrom = from
  if (view.value !== 'log') logFrom.value = view.value === 'settings' ? 'settings' : 'conversation'
  about.value = message
  view.value = 'log'
}

// Settings opens with the focus on its title, so keyboard and screen
// reader users start where the screen does.
function openSettings() {
  backFromLog.value = false
  view.value = 'settings'
  focusOn('settings-title')
}

// Whether Settings is shown on the way back from the log, which puts the
// user where they were: at its Log section, with the focus on "View log".
const backFromLog = ref(false)

// The reader, and where the card it was opened from stood, or the row of
// the Files view, or the question in the message box whose file it is, or the
// row of an opened panel of the dashboard.
const reader = createReader()
let cardStood: CardStanding | null = null
let rowStood: RowStanding | null = null
let quotedOpen: QuotedId | null = null
let panelStood: PanelStanding | null = null
const readerFrom = ref<'conversation' | 'files' | 'box' | 'dashboard'>('conversation')
function openReader(file: AttachedFile, card: HTMLElement) {
  cardStood = conversation.value?.standingOf(card) ?? null
  readerFrom.value = 'conversation'
  reader.open(file)
  view.value = 'reader'
}

// The Files view's list, read through the API alone, and again at each
// notice that the files may have changed, while a file of it stands in the
// reader too.
const outputs = createOutputs(
  (before) => api.outputs(before),
  (path) => api.deleteOutput(path),
)
watch(
  () => state.outputsNoticed,
  () => outputs.refresh(),
)
const filesView = ref<InstanceType<typeof FilesView> | null>(null)
function openFiles() {
  outputs.open()
  view.value = 'files'
}
function readFromFiles(file: AttachedFile, stood: RowStanding) {
  rowStood = stood
  readerFrom.value = 'files'
  reader.open(file)
  view.value = 'reader'
}
function readFromBox(file: AttachedFile, of: QuotedId) {
  quotedOpen = of
  readerFrom.value = 'box'
  reader.open(file)
  view.value = 'reader'
}
const dashboardView = ref<InstanceType<typeof DashboardView> | null>(null)
function readFromDashboard(file: AttachedFile, stood: PanelStanding) {
  panelStood = stood
  readerFrom.value = 'dashboard'
  reader.open(file)
  view.value = 'reader'
}
// Whether the conversation is on the page beneath another view, with no height.
const isBeneath = computed(() => view.value === 'dashboard' || (view.value === 'reader' && readerFrom.value === 'dashboard'))

// The dashboard takes the conversation's place, a way back leads to another view
// than the one it stands in, and what stood above a thing taken out of the
// message box takes that one's: in the first moments of each the frame takes no
// press, but, of the last, on the box's row, which stays where it was.
const { begin: beginFirstMoments, beginRound: beginFirstMomentsRound, guard: firstMoments } = useFirstMoments()
function openDashboard() {
  view.value = 'dashboard'
  beginFirstMoments()
}
function toAnswer(question: QuotedId) {
  view.value = 'conversation'
  beginFirstMoments()
  composer.value?.toAnswer(question)
}
// Whether the share control stands in the top: a question of the reading's
// state alone.
const topShares = computed(() => reader.state.file !== null && shareStands(reader.reading.value, reader.state.sharing) === 'top')

function back() {
  beginFirstMoments()
  if (view.value === 'reader' && readerFrom.value === 'files') {
    const stood = rowStood
    rowStood = null
    reader.close()
    view.value = 'files'
    void nextTick(() => {
      holdTopHeight()
      if (stood) filesView.value?.backToRow(stood)
    })
    return
  }
  if (view.value === 'reader' && readerFrom.value === 'box') {
    const of = quotedOpen
    quotedOpen = null
    reader.close()
    view.value = 'conversation'
    if (of) composer.value?.toFile(of)
    return
  }
  if (view.value === 'reader' && readerFrom.value === 'dashboard') {
    const stood = panelStood
    panelStood = null
    reader.close()
    view.value = 'dashboard'
    void nextTick(() => {
      holdTopHeight()
      if (stood) void dashboardView.value?.backToPanel(stood)
    })
    return
  }
  if (view.value === 'dashboard') {
    view.value = 'conversation'
    focusOn('open-dashboard')
    return
  }
  if (view.value === 'files') {
    outputs.close()
    view.value = 'conversation'
    focusOn('open-files')
    return
  }
  if (view.value === 'reader') {
    const stood = cardStood
    cardStood = null
    reader.close()
    view.value = 'conversation'
    if (stood)
      void nextTick(() => {
        holdTopHeight()
        conversation.value?.backToCard(stood)
      })
    return
  }
  if (view.value === 'log' && logFrom.value === 'settings') {
    backFromLog.value = true
    view.value = 'settings'
    return
  }
  const from = view.value === 'settings' ? 'open-settings' : cameFrom
  cameFrom = null
  view.value = 'conversation'
  if (from === 'open-settings') focusOn(from)
  else if (from)
    void nextTick(() => {
      holdTopHeight()
      conversation.value?.backTo(from.control, { message: from, edge: () => header.value?.getBoundingClientRect().bottom ?? 0 })
    })
}
// The way back's name, by where it leads: from a log opened in Settings to
// Settings, from a file opened out of the Files view or out of a panel of the
// dashboard to that, and from any other to the conversation.
const backNamed = computed(() => {
  if (view.value === 'log') return logFrom.value === 'settings' ? W.settings.backTo : W.log.back
  if (view.value === 'reader') return readerFrom.value === 'files' ? W.outputs.backToFiles : readerFrom.value === 'dashboard' ? W.dashboard.backTo : W.reader.back
  if (view.value === 'files') return W.outputs.back
  return W.settings.back
})
const now = ref(performance.now())
const shown = computed(() => state.requests[0] ?? null)
const agent = computed(() => state.names?.agent ?? '')

function answer(given: Answer) {
  if (shown.value) void store.answer(shown.value.request.id, given)
}

function confirmNames() {
  state.phase = 'names'
}

// "Update now": its confirmation is shown in the conversation while
// nothing holds the update, and is dismissed and forgotten as soon as
// something does, as when a reply begins. Confirming calls
// store.newSession() (POST /api/new-session). The focus returns to "Update
// now". Once the memory is updated and that control is gone, it moves to
// MessageComposer, unless the user writes there already, and except on a touch
// device, where no keyboard should open unasked.
const asking = ref(false)
const askingShown = computed(() => asking.value && view.value === 'conversation' && !updateHeld(state))
const composer = ref<InstanceType<typeof MessageComposer> | null>(null)
function askUpdate() {
  if (updateHeld(state)) return
  asking.value = true
}
function cancelUpdate() {
  asking.value = false
  focusOn('update-now')
}
async function confirmUpdate() {
  if (!askingShown.value) return
  asking.value = false
  focusOn('update-now')
  await store.newSession()
  if (state.newSessionSentence !== null) return
  await nextTick()
  const touch = window.matchMedia?.('(pointer: coarse)').matches ?? false
  if (!document.getElementById('update-now') && !touch) composer.value?.toField()
}
watch(
  () => asking.value && !askingShown.value,
  (gone) => {
    if (!gone) return
    const inQuestion = document.activeElement?.closest('#update-question') != null
    asking.value = false
    if (inQuestion) focusOn('update-now')
  },
)
// The picture open in the viewer, or null.
const viewing = ref<AttachedFile | null>(null)
function backFromViewer() {
  const file = viewing.value!
  viewing.value = null
  dashboardView.value?.backToRow(file)
}

// Whether the agent's dialog is open. Once it closes, the focus is on the
// agent at the top that opened it, in a browser too where a tap focuses
// nothing for it to be given back to.
const agentShown = ref(false)
watch(agentShown, (open) => {
  if (!open) focusOn('open-agent')
})

// Puts a suggested answer in MessageComposer.
function answerWith(words: string) {
  composer.value?.fill(words)
}

// On waking, from a locked phone or a hidden tab, reads the messages, the
// waiting requests and the unsaved sessions again. When the page is
// hidden, store.hide() closes the notices stream.
function wake() {
  if (document.visibilityState !== 'visible') return store.hide()
  if (state.phase === 'ready' || state.phase === 'names') void store.wake()
  else if (state.phase === 'unreachable' || state.phase === 'refused') void store.start()
}
function onPageShow(event: PageTransitionEvent) {
  if (event.persisted) wake()
}

let poll = 0
let tick = 0
let strayDrops = () => {}
function startTicking() {
  if (tick) return
  tick = window.setInterval(() => {
    now.value = performance.now()
  }, 1000)
}
function stopTicking() {
  window.clearInterval(tick)
  tick = 0
}
watch(
  () => state.requests.length > 0,
  (waiting) => {
    now.value = performance.now()
    if (waiting) startTicking()
    else stopTicking()
  },
)

// Fits the App to the visual viewport, so on a phone MessageComposer stays
// above the keyboard, with no safe-area padding under it while the
// keyboard covers the home indicator.
const frame = createFrameReader()

function fit() {
  const { top, height, covered } = frame(window.innerHeight, window.visualViewport, takesText(document.activeElement))
  const root = document.documentElement
  root.style.setProperty('--app-height', `${height}px`)
  root.style.setProperty('--app-top', `${top}px`)
  root.style.setProperty('--app-covered', `${covered}px`)
}

// A view's scroller passes under the top. The top stays in the frame's
// flow, where it was, and the scroller reaches up beneath it by the top's
// height and is padded by as much: its content starts where the top ends,
// as it did, and scrolls on under the top. The scroll padding keeps what
// the focus or a scroll into view brings up clear of the top, and a part
// inside that sticks to the scroller's top sticks below it, inside the
// padding. With no height yet, the scroller stands below the top.
const UNDER_TOP = '-mt-[var(--top-height,0px)] pt-[var(--top-height,0px)] scroll-pt-[var(--top-height,0px)]'
// The conversation's passes under the foot in the same manner: it reaches down
// beneath it by the foot's height and is padded by as much, so that its content
// ends where the foot begins, as it did, and scrolls on under it, and what
// sticks to the scroller's foot sticks above the App's.
const UNDER_FOOT = '-mb-[var(--app-foot,0px)] pb-[var(--app-foot,0px)] scroll-pb-[var(--app-foot,0px)]'
// Where in the top a view stands a row of its own.
const VIEWS_ROW = 'views-row'
// The room of a phone's home indicator, under what stands in the foot, less
// what an on-screen keyboard covers there.
const OVER_INDICATOR = 'mb-[max(0px,calc(env(safe-area-inset-bottom)-var(--app-covered,0px)))]'

// The heights of the top and of the foot as they are drawn, held on the frame
// for UNDER_TOP and UNDER_FOOT. A change of either resizes the scroller in the
// same layout, as it did; the height held here then moves only the scroller's
// edge there and its padding, together, which moves none of its content and
// changes no size its own observers read. A way back to a view holds the top's
// at once, as the view's own top is drawn, so that the view is placed as it will
// stand, though for the same reason its place would be the same without.
const shell = useTemplateRef<HTMLElement>('shell')
const header = useTemplateRef<HTMLElement>('header')
const footer = useTemplateRef<HTMLElement>('footer')
const hold = (name: '--top-height' | '--app-foot', height: number) => shell.value?.style.setProperty(name, `${height}px`)
function holdTopHeight() {
  if (header.value) hold('--top-height', header.value.getBoundingClientRect().height)
}
for (const [part, name] of [[header, '--top-height'], [footer, '--app-foot']] as const) {
  useResizeObserver(
    part,
    ([entry]) => {
      const height = entry?.borderBoxSize[0]?.blockSize
      if (height !== undefined) hold(name, height)
    },
    { box: 'border-box' },
  )
}
// What Tab brings into a view stands clear of the top and of the foot, in a
// browser that does not honour the scroll padding for it too.
useTabClearOfEdges(shell, header, footer)
// Escape in the reader, in the Files view and on the dashboard is its way
// back, but in a dialog over it, which takes Escape for its own, and where a
// part of the view took it first, as a question before a deletion does.
useEventListener(document, 'keydown', (event: KeyboardEvent) => {
  if (event.key !== 'Escape' || !['reader', 'files', 'dashboard'].includes(view.value) || event.defaultPrevented || event.isComposing) return
  if (event.target instanceof Element && event.target.closest('dialog')) return
  event.preventDefault()
  back()
})

onMounted(() => {
  fit()
  window.visualViewport?.addEventListener('resize', fit)
  window.visualViewport?.addEventListener('scroll', fit)
  window.addEventListener('resize', fit)
  document.addEventListener('visibilitychange', wake)
  window.addEventListener('pageshow', onPageShow)
  window.addEventListener('online', wake)
  strayDrops = refuseStrayDrops()
  poll = window.setInterval(() => {
    store.checkStream()
    if (document.visibilityState === 'visible' && state.phase === 'ready') void store.readPermissions()
  }, POLL)
  void store.start()
})

onBeforeUnmount(() => {
  window.visualViewport?.removeEventListener('resize', fit)
  window.visualViewport?.removeEventListener('scroll', fit)
  window.removeEventListener('resize', fit)
  document.removeEventListener('visibilitychange', wake)
  window.removeEventListener('pageshow', onPageShow)
  window.removeEventListener('online', wake)
  strayDrops()
  window.clearInterval(poll)
  stopTicking()
})
</script>

<template>
  <!-- The frame: fixed to what is seen of the window, so the page itself
       never scrolls and each view scrolls in its own part. -->
  <div ref="shell" data-testid="app" class="fixed inset-x-0 top-[var(--app-top,0px)] flex h-[var(--app-height,100dvh)] flex-col overflow-clip" v-bind="firstMoments">
    <main v-if="state.phase === 'opening'" data-testid="phase" class="flex flex-1 flex-col items-center justify-center p-6">
      <p role="status" class="text-sm text-muted-foreground">{{ W.opening }}</p>
    </main>

    <main v-else-if="state.phase === 'unreachable' || state.phase === 'refused'" data-testid="phase" class="flex flex-1 flex-col items-center justify-center p-6">
      <!-- The words alone are the alert a screen reader hears; Retry is
           not read out with them. -->
      <Alert variant="destructive" role="note" class="max-w-column-form">
        <CircleAlertIcon />
        <AlertDescription v-if="state.phase === 'unreachable'" role="alert">{{ W.serverSilent }}</AlertDescription>
        <AlertDescription v-else data-testid="open-refused" role="alert">{{ state.refusedSentence }}</AlertDescription>
        <AlertAction><Button variant="outline" @click="store.start()">{{ W.tryAgain }}</Button></AlertAction>
      </Alert>
    </main>

    <NamesForm v-else-if="state.phase === 'names'" />

    <template v-else>
      <header
        ref="header"
        data-testid="top"
        class="relative z-top flex max-h-2/5 flex-none flex-col"
      >
        <ScrollEdge data-testid="top-ground" :class="view === 'dashboard' && '[--color-background:var(--color-lit)]'" />
        <!-- What the top holds, which scrolls where it is taller than its
             room. It reaches 4 past the top's foot, where it takes no
             press, so that the shadow of a glass runs out there by itself
             and is not cut in a line at the foot. -->
        <div class="pointer-events-none -mb-1 flex min-h-0 flex-col overflow-y-auto pt-[calc(env(safe-area-inset-top)+--spacing(2))] pr-[max(--spacing(4),env(safe-area-inset-right))] pb-[calc(var(--spacing-top-foot)+--spacing(1))] pl-[max(--spacing(4),env(safe-area-inset-left))] max-[22rem]:pr-[max(--spacing(2.5),env(safe-area-inset-right))] max-[22rem]:pl-[max(--spacing(2.5),env(safe-area-inset-left))] *:pointer-events-auto">
          <template v-if="view === 'conversation'">
            <ConversationTop @open-agent="agentShown = true" @open-settings="openSettings" @open-files="openFiles" @update="askUpdate" />
            <Alert v-if="state.banner" data-testid="banner" variant="destructive" role="alert" class="mt-2 md:mx-auto md:w-full md:max-w-column">
              <CircleAlertIcon />
              <AlertDescription>{{ state.banner }}</AlertDescription>
              <AlertAction><Button variant="outline" @click="store.refresh()">{{ W.tryAgain }}</Button></AlertAction>
            </Alert>
          </template>
          <div v-else-if="view === 'dashboard'" :id="VIEWS_ROW" />
          <!-- The way back, and in the reader its share control at the row's
               end. -->
          <div v-else data-testid="top-row" class="flex items-center justify-between gap-2">
            <Glass>
              <Button id="back-to-conversation" size="round" :title="backNamed" :aria-label="backNamed" @click="back"><ChevronLeftIcon /></Button>
            </Glass>
            <Glass v-if="view === 'reader' && topShares">
              <ReaderShare data-testid="reader-share" :reader="reader" />
            </Glass>
          </div>
        </div>
      </header>

      <ConversationView
        v-if="view === 'conversation' || isBeneath"
        v-show="view === 'conversation'"
        ref="conversation"
        :class="[UNDER_TOP, UNDER_FOOT]"
        @confirm-names="confirmNames"
        @what-happened="openLog"
        @answer-with="answerWith"
        @view="(file) => (viewing = file)"
        @read="openReader"
      />
      <LogScreen v-if="view === 'log'" :class="UNDER_TOP" :about="about" @whole="openLog(null)" />
      <ReaderView v-else-if="view === 'reader'" :class="UNDER_TOP" :reader="reader" />
      <FilesView
        v-else-if="view === 'files'"
        ref="filesView"
        :class="UNDER_TOP"
        :list="outputs"
        @view="(file) => (viewing = file)"
        @read="readFromFiles"
      />
      <!-- Settings' scroller: what is kept from the eye in it is placed in
           it, never in the frame. -->
      <div v-else-if="view === 'settings'" data-testid="settings-page" class="relative min-h-0 flex-1 overflow-y-auto" :class="UNDER_TOP">
        <SettingsPanel :back-from-log="backFromLog" :names="state.names" :noticed="state.settingsNoticed" :context="state.context" @open-log="openLog(null)" />
      </div>
      <DashboardView v-if="view === 'dashboard'" ref="dashboardView" :class="UNDER_TOP" :agent="agent" :top="`#${VIEWS_ROW}`" @back="back" @reply="toAnswer" @view="(file) => (viewing = file)" @read="readFromDashboard" />

      <!-- It floats over the conversation's end. At its tallest it has all the
           room under the top, and a pixel more, for the part of one that a share
           of the height may leave. -->
      <footer
        ref="footer"
        data-testid="foot"
        class="pointer-events-none relative z-top flex max-h-[calc(var(--app-height,100dvh)-var(--top-height,0px)+1px)] flex-none flex-col pr-[max(--spacing(3),env(safe-area-inset-right))] pl-[max(--spacing(3),env(safe-area-inset-left))]"
      >
        <ScrollEdge data-testid="foot-ground" edge="bottom" />
        <div v-if="askingShown" data-testid="foot-question" :class="['pt-1 pb-2 md:pointer-fine:pb-5', OVER_INDICATOR]">
          <UpdateQuestion class="pointer-events-auto" :agent="agent" @cancel="cancelUpdate" @go="confirmUpdate" />
        </div>
        <!-- One MessageComposer, kept mounted in every view so typed text
             survives; it is shown only in the conversation. -->
        <MessageComposer
          ref="composer"
          v-slot="{ card }"
          v-show="view === 'conversation' && !askingShown"
          :class="OVER_INDICATOR"
          :agent="agent"
          :waiting="dashboard.state.waiting"
          @open-dashboard="openDashboard"
          @taken-out="beginFirstMomentsRound"
          @view="(file) => (viewing = file)"
          @read="readFromBox"
        >
          <ConversationFacts :reference="card" />
        </MessageComposer>
      </footer>

      <PermissionDialog :shown="shown" :more="state.requests.length - 1" :agent="agent" :now="now" @answer="answer" />
      <PictureViewer :file="viewing" @close="backFromViewer" />
      <AgentDialog v-model:open="agentShown" />
    </template>
  </div>
</template>
