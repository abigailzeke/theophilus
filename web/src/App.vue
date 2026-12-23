<script setup lang="ts">
// App: the App's single page. A view is a state, never a path: the names
// form, the conversation, Settings, the log (whole or for one message),
// the reader (ReaderView), which draws a Markdown or text file of the
// conversation whole, or the Files view (FilesView), which lists the files
// the agent has written under outputs/ in the Workspace.
// - The conversation's top is ConversationTop: the agent, the memory line
//   with "Update now", a folder that opens the Files view, and a gear that
//   opens Settings, which also holds the context usage and the log.
// - The model and the context are shown in the MessageComposer row, by
//   ConversationFacts.
// - The log goes back to where it was opened from: Settings or the
//   conversation.
// - While it is asked, the "Update now" confirmation (UpdateQuestion)
//   replaces MessageComposer, with the model and the context under it.
// - The waiting permission request is shown by PermissionDialog, over
//   whatever view is shown; no view knows of it.
// - A picture of the conversation opens full screen in PictureViewer,
//   over the App, until it is closed.
// - The agent's portrait at the top opens AgentDialog, the agent's photo
//   and bio, over the conversation, until it is closed. The bio is held
//   here (lib/bio.ts), read at the press through the API's read alone, and
//   says when the dialog opens.
// - The reader opens from a document's card, and its top holds the way
//   back and, where the reading says (lib/reader.ts), the share control
//   (ReaderShare). The way back, and Escape, return to the conversation
//   where it stood, with the focus on the card, and the reader lets go of
//   the file. Nothing here holds a reading's bytes or text: the top asks
//   only where the control stands, and the control reads the bytes at the
//   press.
// - The Files view's list is held here (lib/outputs.ts), read as the view
//   opens and again at each notice that the files may have changed, through
//   the API's reads alone. A file of it opens as a card's does, in the viewer
//   or the reader, or by a share or a new tab; from the reader, the way
//   back, and Escape, return to the view where it stood, with the focus on
//   the file's row; and from the view itself, to the conversation, with
//   the focus on the folder control, the list let go.
// - Files dropped anywhere outside the conversation and the box are
//   refused, and never opened by the browser in the App's place
//   (lib/drop.ts).
// - Each view's scroller passes under the top (UNDER_TOP) and is seen
//   passing. The top's ground is the page's own at its upper edge, one
//   surface with the phone's status area, and falls from there, with no
//   line at its foot. It holds no words: every word and every control of
//   the top stands on a ground of its own, in the kit's Bubble, or in an
//   Alert, but the agent's portrait, which is its own.
import { ChevronLeftIcon, CircleAlertIcon } from '@lucide/vue'
import { useEventListener, useResizeObserver } from '@vueuse/core'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Bubble } from '@/components/ui/bubble'
import { Button } from '@/components/ui/button'
import { api, store } from './app'
import type { Answer } from './lib/api'
import { createBio } from './lib/bio'
import type { CardStanding, OpenedFrom } from './lib/conversation'
import type { AttachedFile } from './lib/files'
import type { About } from './lib/log'
import { W } from './lib/words'
import { updateHeld } from './lib/top'
import { createFrameReader, takesText } from './lib/viewport'
import { useTabClearOfTop } from './lib/clear-of-top'
import { refuseStrayDrops } from './lib/drop'
import { createReader, shareStands } from './lib/reader'
import { createOutputs, type RowStanding } from './lib/outputs'
import AgentDialog from './components/AgentDialog.vue'
import ConversationFacts from './components/ConversationFacts.vue'
import ConversationTop from './components/ConversationTop.vue'
import ConversationView from './components/ConversationView.vue'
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
const view = ref<'conversation' | 'settings' | 'log' | 'reader' | 'files'>('conversation')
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
  view.value = 'settings'
  focusOn('settings-title')
}

// The shown SettingsPanel, so returning from the log puts the user where
// they were: at its Log section, with the focus on "View log".
const settingsPanel = ref<InstanceType<typeof SettingsPanel> | null>(null)

// The reader, and where the card it was opened from stood, or the row of
// the Files view.
const reader = createReader()
let cardStood: CardStanding | null = null
let rowStood: RowStanding | null = null
const readerFrom = ref<'conversation' | 'files'>('conversation')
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
// Whether the share control stands in the top: a question of the reading's
// state alone.
const topShares = computed(() => reader.state.file !== null && shareStands(reader.reading.value, reader.state.sharing) === 'top')

function back() {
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
    view.value = 'settings'
    void nextTick(() => settingsPanel.value?.backFromLog())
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
// From a log opened in Settings, back goes to Settings, and its label
// says so; and from a file opened out of the Files view, back goes to it.
const backToSettings = computed(() => view.value === 'log' && logFrom.value === 'settings')
const backToFiles = computed(() => view.value === 'reader' && readerFrom.value === 'files')
// The way back's name and its words, by where it goes.
const backNamed = computed(() => {
  if (backToSettings.value) return undefined
  if (backToFiles.value) return W.outputs.backToFiles
  if (view.value === 'log') return W.log.back
  if (view.value === 'reader') return W.reader.back
  if (view.value === 'files') return W.outputs.back
  return W.settings.back
})
const backWords = computed(() => {
  if (backToSettings.value) return W.settings.title
  if (backToFiles.value) return W.outputs.backToFilesShort
  if (view.value === 'reader') return W.reader.backShort
  if (view.value === 'files') return W.outputs.backShort
  return W.settings.backShort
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
// MessageComposer, except on a touch device, where no keyboard should open
// unasked.
const asking = ref(false)
const askingShown = computed(() => asking.value && view.value === 'conversation' && !updateHeld(state))
const composer = ref<InstanceType<typeof MessageComposer> | null>(null)
// The question's card, which the model's menu under it opens above.
const question = ref<InstanceType<typeof UpdateQuestion> | null>(null)
const questionCard = computed(() => (question.value?.$el as HTMLElement | undefined) ?? null)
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
  if (!document.getElementById('update-now') && !touch) document.getElementById('composer-text')?.focus({ preventScroll: true })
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

// The agent's bio, and whether the agent's dialog is open, once the bio's
// reading says that it may be. It opens over the conversation alone: where
// another view, a picture or a permission request has come between the press
// and then, it does not, and covers none of them. Once it closes, the bio is
// let go, and the focus is on the portrait that opened it, in a browser too
// where a tap focuses nothing for it to be given back to.
const bio = createBio(() => api.agentProfile())
const agentShown = ref(false)
async function openAgent() {
  await bio.open()
  if (view.value === 'conversation' && !viewing.value && !shown.value) agentShown.value = true
  else bio.close()
}
watch(agentShown, (open) => {
  if (open) return
  bio.close()
  focusOn('open-agent')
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

// The top's height as it is drawn, held on the frame for UNDER_TOP. A change
// of the top's height resizes the scroller in the same layout, as it did;
// the height held here then moves only the scroller's upper edge and its
// padding, together, which moves none of its content and changes no size
// its own observers read. A way back to the conversation holds it at once,
// as the conversation's own top is drawn, before the conversation is
// placed, so that the placing is not taken for a view that then resized.
const shell = useTemplateRef<HTMLElement>('shell')
const header = useTemplateRef<HTMLElement>('header')
const holdTop = (height: number) => shell.value?.style.setProperty('--top-height', `${height}px`)
function holdTopHeight() {
  if (header.value) holdTop(header.value.getBoundingClientRect().height)
}
useResizeObserver(
  header,
  ([entry]) => {
    const height = entry?.borderBoxSize[0]?.blockSize
    if (height !== undefined) holdTop(height)
  },
  { box: 'border-box' },
)
// What Tab brings into a view stands clear of the top, in a browser that
// does not honour the scroll padding for it too.
useTabClearOfTop(shell, header)
// Escape in the reader and in the Files view is its way back, but in a
// dialog over it, which takes Escape for its own, and where a part of the
// view took it first, as a question before a deletion does.
useEventListener(document, 'keydown', (event: KeyboardEvent) => {
  if (event.key !== 'Escape' || (view.value !== 'reader' && view.value !== 'files') || event.defaultPrevented || event.isComposing) return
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
  <div ref="shell" data-testid="app" class="fixed inset-x-0 top-[var(--app-top,0px)] flex h-[var(--app-height,100dvh)] flex-col overflow-clip">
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
        class="relative z-top flex max-h-2/5 flex-none flex-col overflow-y-auto pt-[calc(env(safe-area-inset-top)+--spacing(2))] pr-[max(--spacing(2),env(safe-area-inset-right))] pb-top-foot md:pr-[max(--spacing(4),env(safe-area-inset-right))]"
        :class="
          view === 'conversation'
            ? 'pl-[max(--spacing(4),env(safe-area-inset-left))] md:pl-[max(--spacing(6),env(safe-area-inset-left))]'
            : 'pl-[max(--spacing(2),env(safe-area-inset-left))] md:pl-[max(--spacing(4),env(safe-area-inset-left))]'
        "
      >
        <!-- The top's ground, a layer of its own beneath what the top holds:
             the page's ground at full strength in its first point, falling to
             the theme's top-ground by the middle and to nothing at the foot.
             What passes is seen through it as it is; the bubbles alone
             soften what passes under them. -->
        <div data-testid="top-ground" class="absolute inset-0 -z-1 bg-linear-to-b from-background from-1% via-background/top-ground to-transparent" />
        <template v-if="view === 'conversation'">
          <ConversationTop @open-agent="openAgent" @open-settings="openSettings" @open-files="openFiles" @update="askUpdate" />
          <Alert v-if="state.banner" data-testid="banner" variant="destructive" role="alert" class="mt-2 mr-2 w-auto md:mx-auto md:w-full md:max-w-column">
            <CircleAlertIcon />
            <AlertDescription>{{ state.banner }}</AlertDescription>
            <AlertAction><Button variant="outline" @click="store.refresh()">{{ W.tryAgain }}</Button></AlertAction>
          </Alert>
        </template>
        <!-- The way back, and in the reader its share control at the row's
             end. -->
        <div v-else data-testid="top-row" class="flex items-center justify-between gap-2">
          <Bubble holds="control">
            <Button
              id="back-to-conversation"
              size="slim"
              class="gap-1 pr-3.25 pl-1.25 text-base font-semibold"
              :aria-label="backNamed"
              @click="back"
            >
              <ChevronLeftIcon class="size-icon" />{{ backWords }}
            </Button>
          </Bubble>
          <Bubble v-if="view === 'reader' && topShares" holds="control">
            <ReaderShare data-testid="reader-share" :reader="reader" />
          </Bubble>
        </div>
      </header>

      <ConversationView
        v-if="view === 'conversation'"
        ref="conversation"
        :class="UNDER_TOP"
        @confirm-names="confirmNames"
        @what-happened="openLog"
        @answer-with="answerWith"
        @view="(file) => (viewing = file)"
        @read="openReader"
      />
      <LogScreen v-else-if="view === 'log'" :class="UNDER_TOP" :about="about" @whole="openLog(null)" />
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
      <div v-else data-testid="settings-page" class="relative min-h-0 flex-1 overflow-y-auto" :class="UNDER_TOP">
        <SettingsPanel ref="settingsPanel" :names="state.names" :noticed="state.settingsNoticed" :context="state.context" @open-log="openLog(null)" />
      </div>

      <!-- The foot keeps the home indicator's room under the box, less what
           an on-screen keyboard already covers there (--app-covered). -->
      <footer
        data-testid="foot"
        class="flex flex-none flex-col pr-[max(--spacing(3),env(safe-area-inset-right))] pb-[max(0px,calc(env(safe-area-inset-bottom)-var(--app-covered,0px)))] pl-[max(--spacing(3),env(safe-area-inset-left))]"
      >
        <div v-if="askingShown" class="pt-1">
          <UpdateQuestion ref="question" :agent="agent" @cancel="cancelUpdate" @go="confirmUpdate" />
          <!-- The model and the context stay in view under UpdateQuestion,
               which replaces MessageComposer, where they are usually shown. -->
          <div data-testid="foot-facts" class="mx-auto mt-1 flex w-full max-w-column px-1 pb-2 md:pointer-fine:pb-5">
            <ConversationFacts :reference="questionCard" />
          </div>
        </div>
        <!-- One MessageComposer, kept mounted in every view so typed text
             survives; it is shown only in the conversation. -->
        <MessageComposer ref="composer" v-slot="{ card }" v-show="view === 'conversation' && !askingShown" :agent="agent">
          <ConversationFacts :reference="card" />
        </MessageComposer>
      </footer>

      <PermissionDialog :shown="shown" :more="state.requests.length - 1" :agent="agent" :now="now" @answer="answer" />
      <PictureViewer :file="viewing" @close="viewing = null" />
      <AgentDialog v-model:open="agentShown" :bio="bio" />
    </template>
  </div>
</template>
