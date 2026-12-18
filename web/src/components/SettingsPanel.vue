<script setup lang="ts">
// SettingsPanel: the Settings screen, in four sections, each with a
// heading and a line describing it:
// - Agent: the agent's portrait, name and photo, then ModelsGroup and
//   ConnectionsGroup;
// - Session: the open session's context usage;
// - You: the user's name, this device's appearance, and the permissions.
//   Each saved permission is described in the words "Always allow" used,
//   with a control that removes it. The "Allow all shell commands" switch
//   has its warning always beside it, and under that, when a change takes
//   effect;
// - Log: the control that opens the log.
// On a wide screen, an index beside the sections names the four, moves to
// each and marks the one in view. On a phone the index is hidden and the
// sections follow one another. The component does not depend on where it
// is shown.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api } from '../app'
import type { Grant, Names } from '../lib/api'
import { APPEARANCES, appearanceKept, appliedAppearance, chooseAppearance, followAppearance, type Appearance } from '../lib/appearance'
import type { ContextNumbers } from '../lib/context'
import { grantWords } from '../lib/grants'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import ConnectionsGroup from './ConnectionsGroup.vue'
import ContextBar from './ContextBar.vue'
import ModelsGroup from './ModelsGroup.vue'
import PhotoControl from './PhotoControl.vue'
import WordsText from './WordsText'

const props = defineProps<{ names: Names | null; noticed?: number; context?: ContextNumbers | null }>()
const emit = defineEmits<{ openLog: [] }>()

const grants = ref<Grant[]>([])
const everyShell = ref(false)
const loaded = ref(false)
const reading = ref(true)
const sentence = ref<string | null>(null)
const removing = ref<Record<string, boolean>>({})
// While the shell setting saves, its switch is aria-busy and aria-disabled
// and ignores presses. It is never disabled, which would lose the keyboard
// focus.
const switching = ref(false)

function refused(result: { kind: 'unreachable' } | { kind: 'refused'; error: string }): string {
  if (result.kind === 'unreachable') return W.settings.unreachable
  if (result.error === 'unknown_grant') return W.settings.unknown_grant
  if (result.error === 'settings_unreadable') return W.settings.settings_unreadable
  return W.settings.failed
}

// Reads the grants and the shell setting from the server, and shows them.
// Returns whether the read succeeded.
async function read(): Promise<boolean> {
  reading.value = true
  const result = await api.grants()
  reading.value = false
  if (!result.ok) {
    sentence.value = refused(result)
    return false
  }
  grants.value = result.data.grants
  everyShell.value = result.data.every_shell_command
  loaded.value = true
  return true
}

// After a change or removal whose answer was lost or refused, reads the
// settings again and shows what the server holds. The server may have
// applied the change before the answer was lost.
async function readAgain(result: { kind: 'unreachable' } | { kind: 'refused'; error: string }) {
  const said = refused(result)
  if (await read()) sentence.value = result.kind === 'unreachable' ? W.settings.reread : said
}

async function remove(grant: Grant) {
  const id = grant.id
  if (!id || removing.value[id]) return
  removing.value = { ...removing.value, [id]: true }
  sentence.value = null
  const result = await api.removeGrant(id)
  removing.value = { ...removing.value, [id]: false }
  if (result.ok) await read()
  else await readAgain(result)
}

async function toggle() {
  if (switching.value || !loaded.value) return
  switching.value = true
  sentence.value = null
  const result = await api.everyShellCommand(!everyShell.value)
  switching.value = false
  if (result.ok) everyShell.value = result.data.every_shell_command
  else await readAgain(result)
}

// The appearance as the page shows it. A choice applies at once, and one
// made in another tab is shown too. If the browser could not store a
// choice, a line under it says so until a choice is stored.
const appearance = ref<Appearance>(appliedAppearance())
const unkept = ref(!appearanceKept())
const APPEARANCE_WORDS: Record<Appearance, string> = {
  system: W.settings.appearanceSystem,
  light: W.settings.appearanceLight,
  dark: W.settings.appearanceDark,
}
function choose(choice: Appearance) {
  appearance.value = choice
  unkept.value = !chooseAppearance(choice)
}
let stopFollowing: () => void = () => {}

// The four sections in order, with their index labels. Each is the element
// `settings-section-<key>`, headed by `settings-<key>`.
type SectionKey = 'agent' | 'session' | 'you' | 'log'
const SECTIONS: ReadonlyArray<{ key: SectionKey; label: string }> = [
  { key: 'agent', label: W.settings.agentHeading },
  { key: 'session', label: W.settings.sessionHeading },
  { key: 'you', label: W.settings.youHeading },
  { key: 'log', label: W.settings.logHeading },
]
const settings = ref<HTMLElement | null>(null)
const index = ref<HTMLElement | null>(null)
const current = ref<SectionKey>('agent')
// The section moved to from the index or back from the log. It stays the
// current section until the user scrolls or presses, since the last two
// sections may never reach the top. Settings' contents, which load as it
// is shown, may grow above it; onGrown() keeps it in place.
let moved: SectionKey | null = null
let scroller: HTMLElement | null = null
let growing: ResizeObserver | null = null

// The nearest scrolling ancestor, or null when Settings scrolls with the
// window.
function scrollerOf(element: HTMLElement | null): HTMLElement | null {
  for (let at = element?.parentElement ?? null; at; at = at.parentElement) {
    const overflow = getComputedStyle(at).overflowY
    if (overflow === 'auto' || overflow === 'scroll') return at
  }
  return null
}

// The section in view: the last whose top has passed a line near the top
// of the viewport. At the end of the scroll range, the last section.
function inView(): SectionKey {
  const top = scroller ? scroller.getBoundingClientRect().top : 0
  const height = scroller ? scroller.clientHeight : window.innerHeight
  if (scroller && scroller.scrollHeight > scroller.clientHeight + 2 && scroller.scrollTop > 0 && scroller.scrollTop + scroller.clientHeight >= scroller.scrollHeight - 2) {
    return SECTIONS[SECTIONS.length - 1].key
  }
  const line = top + Math.min(120, height / 4)
  let found = SECTIONS[0].key
  for (const section of SECTIONS) {
    const element = document.getElementById(`settings-section-${section.key}`)
    if (element && element.getBoundingClientRect().top <= line) found = section.key
  }
  return found
}

function onScroll() {
  // Only while the index is shown, and not while a move from it is in
  // effect.
  if (moved !== null || !index.value || index.value.offsetParent === null) return
  current.value = inView()
}
// The user's own scrolling or pressing ends a move: the wheel, a touch, a
// scrolling key, or a press anywhere in the scroller.
const SCROLL_KEYS = new Set(['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '])
function onOwnScroll(event: Event) {
  if (event instanceof KeyboardEvent && !SCROLL_KEYS.has(event.key)) return
  moved = null
}

// Scrolls a section's top to the top of the scroller, less the section's
// scroll-margin-top, and scrolls nothing else. scrollIntoView would also
// scroll every scrollable ancestor, the App's frame among them, moving the
// top bar and its back control out of the window.
function toTop(key: SectionKey) {
  const section = document.getElementById(`settings-section-${key}`)
  if (!section) return
  const within = scroller ?? scrollerOf(settings.value)
  const margin = parseFloat(getComputedStyle(section).scrollMarginTop) || 0
  const by = section.getBoundingClientRect().top - (within ? within.getBoundingClientRect().top : 0) - margin
  if (within) within.scrollTop += by
  else window.scrollBy(0, by)
}

// When Settings' contents resize, keeps the section moved to in place.
function onGrown() {
  if (moved !== null) toTop(moved)
}

// Moves to a section from the index: scrolls its top into place and
// focuses its heading, so keyboard navigation continues from there.
function moveTo(key: SectionKey) {
  showSection(key)
  void nextTick(() => document.getElementById(`settings-${key}`)?.focus({ preventScroll: true }))
}

function showSection(key: SectionKey) {
  moved = key
  current.value = key
  toTop(key)
}

// On returning from the log: the Log section in view and marked current,
// and the focus on "View log".
function backFromLog() {
  showSection('log')
  document.getElementById('open-log')?.focus({ preventScroll: true })
}
defineExpose({ backFromLog })

const OWN_SCROLL = ['wheel', 'touchmove', 'keydown', 'pointerdown'] as const
onMounted(() => {
  void read()
  stopFollowing = followAppearance((choice) => {
    appearance.value = choice
    unkept.value = false
  })
  scroller = scrollerOf(settings.value)
  const target: EventTarget = scroller ?? window
  target.addEventListener('scroll', onScroll, { passive: true })
  for (const type of OWN_SCROLL) target.addEventListener(type, onOwnScroll, { passive: true })
  const sections = settings.value?.querySelector('.settings-sections')
  if (sections) {
    growing = new ResizeObserver(onGrown)
    growing.observe(sections)
  }
})
onBeforeUnmount(() => {
  stopFollowing()
  growing?.disconnect()
  const target: EventTarget = scroller ?? window
  target.removeEventListener('scroll', onScroll)
  for (const type of OWN_SCROLL) target.removeEventListener(type, onOwnScroll)
})
// Reads the settings again on each settings notice, from any device.
watch(() => props.noticed, () => void read())

const agent = computed(() => props.names?.agent ?? '')
</script>

<template>
  <section ref="settings" data-testid="settings-panel" class="settings" aria-labelledby="settings-title">
    <h1 id="settings-title" class="settings-title" tabindex="-1">{{ W.settings.title }}</h1>

    <nav ref="index" data-testid="settings-index" class="settings-index" :aria-label="W.settings.sectionsIndex">
      <ul>
        <li v-for="section in SECTIONS" :key="section.key">
          <button
            :id="`settings-index-${section.key}`"
            class="settings-index-item"
            type="button"
            :aria-current="current === section.key ? 'location' : undefined"
            @click="moveTo(section.key)"
          >
            {{ section.label }}
          </button>
        </li>
      </ul>
    </nav>

    <div data-testid="settings-sections" class="settings-sections">
      <section id="settings-section-agent" data-testid="settings-section" class="settings-section" aria-labelledby="settings-agent">
        <div class="settings-section-head">
          <h2 id="settings-agent" data-testid="settings-section-title" class="settings-section-title" tabindex="-1">{{ W.settings.agentHeading }}</h2>
          <p data-testid="settings-section-says" class="settings-section-says">{{ W.settings.agentSays }}</p>
        </div>
        <div data-testid="profile" class="profile">
          <AgentPortrait :name="agent" size="settings" :photo="names?.photo ?? null" />
          <div class="profile-text flex flex-col gap-2">
            <dl>
              <dt data-testid="profile-label" class="profile-label">{{ W.settings.agent }}</dt>
              <dd data-testid="profile-name" class="profile-name"><bdi>{{ agent }}</bdi></dd>
            </dl>
            <PhotoControl :agent="agent" place="settings" :photo="names?.photo ?? null" />
          </div>
        </div>
        <ModelsGroup :noticed="props.noticed" />
        <ConnectionsGroup :noticed="props.noticed" />
      </section>

      <section id="settings-section-session" data-testid="settings-section" class="settings-section" aria-labelledby="settings-session">
        <div class="settings-section-head">
          <h2 id="settings-session" data-testid="settings-section-title" class="settings-section-title" tabindex="-1">{{ W.settings.sessionHeading }}</h2>
          <p data-testid="settings-section-says" class="settings-section-says">{{ W.settings.sessionSays }}</p>
        </div>
        <div data-testid="settings-context" class="settings-context">
          <ContextBar :numbers="context ?? null" />
          <p data-testid="settings-says" class="settings-says">{{ W.settings.contextResets }}</p>
        </div>
      </section>

      <section id="settings-section-you" data-testid="settings-section" class="settings-section" aria-labelledby="settings-you">
        <div class="settings-section-head">
          <h2 id="settings-you" data-testid="settings-section-title" class="settings-section-title" tabindex="-1">{{ W.settings.youHeading }}</h2>
          <p data-testid="settings-section-says" class="settings-section-says">{{ W.settings.youSays }}</p>
        </div>
        <dl data-testid="settings-user" class="settings-row settings-user">
          <dt class="settings-row-label">{{ W.settings.user }}</dt>
          <dd class="settings-row-value"><bdi>{{ names?.user ?? '' }}</bdi></dd>
        </dl>
        <div class="settings-row">
          <span id="appearance-label" class="settings-row-label">{{ W.settings.appearance }}</span>
          <div data-testid="appearance" class="appearance" role="radiogroup" aria-labelledby="appearance-label">
            <label v-for="choice in APPEARANCES" :key="choice" class="appearance-choice" :class="{ chosen: appearance === choice }">
              <input
                :id="`appearance-${choice}`"
                type="radio"
                name="appearance"
                :value="choice"
                :checked="appearance === choice"
                :aria-describedby="unkept ? 'appearance-unkept' : undefined"
                @change="choose(choice)"
              />
              <span>{{ APPEARANCE_WORDS[choice] }}</span>
            </label>
          </div>
        </div>
        <p v-if="unkept" id="appearance-unkept" data-testid="settings-says" class="settings-says appearance-unkept" role="status">{{ W.settings.appearanceUnkept }}</p>

        <section data-testid="settings-permissions" class="settings-permissions" aria-labelledby="settings-permissions">
          <h3 id="settings-permissions" data-testid="settings-sub" class="settings-sub">{{ W.settings.permissionsHeading }}</h3>
          <h4 data-testid="settings-subheading" class="settings-subheading">{{ W.settings.grants }}</h4>
          <p data-testid="settings-says" class="settings-says">{{ W.settings.grantsSay }}</p>
          <p v-if="sentence" class="form-error" role="alert">{{ sentence }}</p>
          <p v-if="reading && !loaded" data-testid="settings-says" class="settings-says" role="status">{{ W.settings.reading }}</p>
          <ul v-if="grants.length" data-testid="grants" class="grants">
            <li v-for="grant in grants" :key="grant.id ?? JSON.stringify(grant)" data-testid="grant" class="grant">
              <p data-testid="grant-words" class="grant-words"><WordsText :words="grantWords(grant)" capital />.</p>
              <button data-variant="outline" class="button" type="button" :disabled="!grant.id || removing[grant.id]" @click="remove(grant)">
                {{ grant.id && removing[grant.id] ? W.settings.removing : W.settings.remove }}
              </button>
            </li>
          </ul>
          <p v-else-if="loaded" data-testid="settings-says" class="settings-says">{{ W.settings.none }}</p>

          <button
            data-testid="every-shell-command"
            class="switch"
            type="button"
            role="switch"
            :aria-checked="everyShell ? 'true' : 'false'"
            aria-describedby="shell-warning shell-change"
            :aria-disabled="switching || !loaded ? 'true' : undefined"
            :aria-busy="switching ? 'true' : undefined"
            @click="toggle"
          >
            <span data-testid="switch-label" class="switch-label">{{ W.settings.shell }}</span>
            <span data-testid="switch-state" class="switch-state">{{ everyShell ? W.settings.on : W.settings.off }}</span>
            <span data-testid="switch-track" class="switch-track" aria-hidden="true"><span class="switch-thumb"></span></span>
          </button>
          <!-- One paragraph, drawn as two blocks: the warning, and under it
               when a change takes effect. -->
          <p data-testid="shell-risk" class="risk"><span id="shell-warning" class="risk-warning">{{ W.settings.risk }} {{ W.settings.checks }}</span> <span id="shell-change" class="risk-change">{{ W.settings.change }}</span></p>
        </section>
      </section>

      <section id="settings-section-log" data-testid="settings-section" class="settings-section" aria-labelledby="settings-log">
        <div class="settings-section-head">
          <h2 id="settings-log" data-testid="settings-section-title" class="settings-section-title" tabindex="-1">{{ W.settings.logHeading }}</h2>
          <p v-if="agent" data-testid="settings-section-says" class="settings-section-says">{{ W.settings.logSays[0] }}<bdi>{{ agent }}</bdi>{{ W.settings.logSays[1] }}</p>
          <p v-else data-testid="settings-section-says" class="settings-section-says">{{ W.settings.logSaysNoName }}</p>
        </div>
        <div class="row-actions">
          <button id="open-log" data-variant="outline" class="button" type="button" @click="emit('openLog')">{{ W.log.open }}</button>
        </div>
      </section>
    </div>
  </section>
</template>
