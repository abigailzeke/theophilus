<script setup lang="ts">
// App: the App's single page. A view is a state, never a path: the names
// form, the conversation, Settings, or the log (whole or for one message).
// - The conversation's top is ConversationTop: the agent, the memory line
//   with "Update now", and a gear that opens Settings, which also holds
//   the context usage and the log.
// - The model and the context are shown in the MessageComposer row, by
//   ConversationFacts.
// - The log goes back to where it was opened from: Settings or the
//   conversation.
// - While it is asked, the "Update now" confirmation (UpdateQuestion)
//   replaces MessageComposer, with the model and the context under it.
// - The waiting permission request is shown by PermissionDialog, over
//   whatever view is shown; no view knows of it.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { store } from './app'
import type { Answer } from './lib/api'
import type { About } from './lib/log'
import { W } from './lib/words'
import { updateHeld } from './lib/top'
import { createFrameReader, takesText } from './lib/viewport'
import ConversationFacts from './components/ConversationFacts.vue'
import ConversationTop from './components/ConversationTop.vue'
import ConversationView from './components/ConversationView.vue'
import LogScreen from './components/LogScreen.vue'
import MessageComposer from './components/MessageComposer.vue'
import NamesForm from './components/NamesForm.vue'
import PermissionDialog from './components/PermissionDialog.vue'
import SettingsPanel from './components/SettingsPanel.vue'
import UpdateQuestion from './components/UpdateQuestion.vue'

// How often, in milliseconds, to read the waiting permission requests
// while the App is in view.
const POLL = 3000

const state = store.state
const view = ref<'conversation' | 'settings' | 'log'>('conversation')
// The message whose log is shown, or null for the whole log.
const about = ref<About | null>(null)
// The view the log was opened from; going back returns to it.
const logFrom = ref<'conversation' | 'settings'>('conversation')

// ID of the conversation control the log was opened from. Going back
// focuses it.
let cameFrom: string | null = null

const focusOn = (id: string | null) =>
  void nextTick(() => {
    if (id) document.getElementById(id)?.focus({ preventScroll: true })
  })

function openLog(message: About | null, from?: string) {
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

function back() {
  if (view.value === 'log' && logFrom.value === 'settings') {
    view.value = 'settings'
    void nextTick(() => settingsPanel.value?.backFromLog())
    return
  }
  const from = view.value === 'settings' ? 'open-settings' : cameFrom
  cameFrom = null
  view.value = 'conversation'
  focusOn(from)
}
// From a log opened in Settings, back goes to Settings, and its label
// says so.
const backToSettings = computed(() => view.value === 'log' && logFrom.value === 'settings')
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

onMounted(() => {
  fit()
  window.visualViewport?.addEventListener('resize', fit)
  window.visualViewport?.addEventListener('scroll', fit)
  window.addEventListener('resize', fit)
  document.addEventListener('visibilitychange', wake)
  window.addEventListener('pageshow', onPageShow)
  window.addEventListener('online', wake)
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
  window.clearInterval(poll)
  stopTicking()
})
</script>

<template>
  <div data-testid="app" class="shell">
    <main v-if="state.phase === 'opening'" data-testid="phase" class="centre">
      <p role="status">{{ W.opening }}</p>
    </main>

    <main v-else-if="state.phase === 'unreachable'" data-testid="phase" class="centre">
      <p role="alert">{{ W.serverSilent }}</p>
      <button data-variant="default" class="button primary" type="button" @click="store.start()">{{ W.tryAgain }}</button>
    </main>

    <main v-else-if="state.phase === 'refused'" data-testid="phase" class="centre">
      <p data-testid="open-refused" class="open-refused" role="alert">{{ state.refusedSentence }}</p>
      <button data-variant="default" class="button primary" type="button" @click="store.start()">{{ W.tryAgain }}</button>
    </main>

    <NamesForm v-else-if="state.phase === 'names'" />

    <template v-else>
      <header data-testid="top" class="top" :class="{ 'top-back': view !== 'conversation' }">
        <template v-if="view === 'conversation'">
          <ConversationTop @open-settings="openSettings" @update="askUpdate" />
          <div v-if="state.banner" data-testid="banner" class="banner" role="alert">
            <p>{{ state.banner }}</p>
            <button data-variant="outline" class="button" type="button" @click="store.refresh()">{{ W.tryAgain }}</button>
          </div>
        </template>
        <template v-else>
          <button
            id="back-to-conversation"
            class="back"
            type="button"
            :aria-label="backToSettings ? undefined : view === 'log' ? W.log.back : W.settings.back"
            @click="back"
          >
            <span class="chev" aria-hidden="true"></span>{{ backToSettings ? W.settings.title : W.settings.backShort }}
          </button>
        </template>
      </header>

      <ConversationView v-if="view === 'conversation'" @confirm-names="confirmNames" @what-happened="openLog" @answer-with="answerWith" />
      <LogScreen v-else-if="view === 'log'" :about="about" @whole="openLog(null)" />
      <div v-else data-testid="settings-page" class="settings-page">
        <SettingsPanel ref="settingsPanel" :names="state.names" :noticed="state.settingsNoticed" :context="state.context" @open-log="openLog(null)" />
      </div>

      <footer data-testid="foot" class="foot">
        <UpdateQuestion v-if="askingShown" :agent="agent" @cancel="cancelUpdate" @go="confirmUpdate" />
        <!-- The model and the context stay in view under UpdateQuestion,
             which replaces MessageComposer, where they are usually shown. -->
        <div v-if="askingShown" data-testid="foot-facts" class="foot-facts"><ConversationFacts /></div>
        <!-- One MessageComposer, kept mounted in every view so typed text
             survives; it is shown only in the conversation. -->
        <MessageComposer ref="composer" v-show="view === 'conversation' && !askingShown" :agent="agent">
          <ConversationFacts />
        </MessageComposer>
      </footer>

      <PermissionDialog :shown="shown" :more="state.requests.length - 1" :agent="agent" :now="now" @answer="answer" />
    </template>
  </div>
</template>
