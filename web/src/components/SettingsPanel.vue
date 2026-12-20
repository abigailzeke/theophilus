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
//
// As A draws it: a page padded within the column, its sides clear of the
// safe areas; each section a heading and its line over a card of
// groups, split by hairlines; the context, and the week's usage while the
// server reports one, as bars; Appearance as segments; and the shell
// switch as a row, its warning a red band under it.
import { TriangleAlertIcon } from '@lucide/vue'
import { unrefElement } from '@vueuse/core'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch, type ComponentPublicInstance } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { FieldError } from '@/components/ui/field'
import { Item, ItemActions, ItemGroup, ItemText } from '@/components/ui/item'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Switch } from '@/components/ui/switch'
import { api, store } from '../app'
import type { Grant, Names } from '../lib/api'
import { APPEARANCES, appearanceKept, appliedAppearance, chooseAppearance, followAppearance, type Appearance } from '../lib/appearance'
import { useNow } from '../lib/clock'
import { contextHalf, contextReading, type ContextNumbers } from '../lib/context'
import { grantWords } from '../lib/grants'
import { underTop } from '../lib/viewport'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import ConnectionsGroup from './ConnectionsGroup.vue'
import MeterBar from './MeterBar.vue'
import ModelsGroup from './ModelsGroup.vue'
import PhotoControl from './PhotoControl.vue'
import SettingsIndex from './SettingsIndex.vue'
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

// The context, as its bar draws it, amber from half; and the week's
// usage, in percent, while the server reports one before its reset, read
// by the clock every reader shares.
const context = computed(() => contextReading(props.context ?? null))
const half = computed(() => contextHalf(props.context ?? null))
const now = useNow()
const usage = computed(() => store.drawnPercent(now.value))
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
const settings = useTemplateRef<HTMLElement>('settings')
const index = useTemplateRef<ComponentPublicInstance>('index')
const sections = useTemplateRef<HTMLElement>('sections')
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
// of what is seen, below the App's top. At the end of the scroll range,
// the last section.
function inView(): SectionKey {
  const under = scroller ? underTop(scroller) : 0
  const top = scroller ? scroller.getBoundingClientRect().top + under : 0
  const height = scroller ? scroller.clientHeight - under : window.innerHeight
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
  const nav = unrefElement(index) as HTMLElement | null | undefined
  if (moved !== null || !nav || nav.offsetParent === null) return
  current.value = inView()
}
// The user's own scrolling or pressing ends a move: the wheel, a touch, a
// scrolling key, or a press anywhere in the scroller.
const SCROLL_KEYS = new Set(['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '])
function onOwnScroll(event: Event) {
  if (event instanceof KeyboardEvent && !SCROLL_KEYS.has(event.key)) return
  moved = null
}

// Scrolls a section's top to the top of what is seen of the scroller, below
// the App's top, less the section's scroll-margin-top, and scrolls nothing
// else. scrollIntoView would also scroll every scrollable ancestor, the
// App's frame among them, moving the top bar and its back control out of
// the window.
function toTop(key: SectionKey) {
  const section = document.getElementById(`settings-section-${key}`)
  if (!section) return
  const within = scroller ?? scrollerOf(settings.value)
  const margin = parseFloat(getComputedStyle(section).scrollMarginTop) || 0
  const by = section.getBoundingClientRect().top - (within ? within.getBoundingClientRect().top + underTop(within) : 0) - margin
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
  if (sections.value) {
    growing = new ResizeObserver(onGrown)
    growing.observe(sections.value)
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
  <section
    ref="settings"
    data-testid="settings-panel"
    class="mx-auto max-w-column pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-8 pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16 lg:grid lg:max-w-none lg:grid-cols-[--spacing(48)_minmax(0,var(--container-column))] lg:justify-center lg:gap-x-10"
    aria-labelledby="settings-title"
  >
    <h1 id="settings-title" class="font-heading text-2xl font-semibold wrap-anywhere md:pointer-fine:text-3xl lg:col-start-2" tabindex="-1">{{ W.settings.title }}</h1>

    <!-- Beside the sections on a wide screen, level with the first, and
         held in view as they scroll. -->
    <SettingsIndex
      ref="index"
      class="hidden lg:sticky lg:top-4 lg:col-start-1 lg:row-start-2 lg:mt-6 lg:block lg:self-start"
      :label="W.settings.sectionsIndex"
      :sections="SECTIONS"
      :current="current"
      @move="moveTo"
    />

    <div ref="sections" data-testid="settings-sections" class="mt-6 flex flex-col gap-10 lg:col-start-2">
      <section id="settings-section-agent" data-testid="settings-section" class="flex scroll-mt-4 flex-col gap-4" aria-labelledby="settings-agent">
        <div>
          <h2 id="settings-agent" data-testid="settings-section-title" class="font-heading text-xl font-semibold" tabindex="-1">{{ W.settings.agentHeading }}</h2>
          <p data-testid="settings-section-says" class="mt-1 text-sm text-muted-foreground">{{ W.settings.agentSays }}</p>
        </div>
        <Card>
          <!-- The name's column beside the portrait, as wide as the room
               allows, and under it only where its narrowest cannot fit. -->
          <CardContent data-testid="profile" class="flex-row flex-wrap items-center">
            <AgentPortrait :name="agent" size="settings" :photo="names?.photo ?? null" />
            <div class="flex w-min grow flex-col gap-2">
              <dl>
                <dt data-testid="profile-label" class="text-sm text-muted-foreground">{{ W.settings.agent }}</dt>
                <dd data-testid="profile-name" class="text-xl font-semibold tracking-normal wrap-anywhere"><bdi>{{ agent }}</bdi></dd>
              </dl>
              <PhotoControl :agent="agent" place="settings" :photo="names?.photo ?? null" />
            </div>
          </CardContent>
          <ModelsGroup :noticed="props.noticed" />
          <!-- Connections draws its own groups of the card. -->
          <ConnectionsGroup :noticed="props.noticed" />
        </Card>
      </section>

      <section id="settings-section-session" data-testid="settings-section" class="flex scroll-mt-4 flex-col gap-4" aria-labelledby="settings-session">
        <div>
          <h2 id="settings-session" data-testid="settings-section-title" class="font-heading text-xl font-semibold" tabindex="-1">{{ W.settings.sessionHeading }}</h2>
          <p data-testid="settings-section-says" class="mt-1 text-sm text-muted-foreground">{{ W.settings.sessionSays }}</p>
        </div>
        <Card>
          <CardContent data-testid="settings-context">
            <MeterBar data-testid="context-bar" :label="W.context.label" v-bind="context" :warn="half" />
            <p data-testid="settings-says" class="text-sm text-muted-foreground">{{ W.settings.contextResets }}</p>
            <MeterBar v-if="usage !== null" data-testid="usage-bar" :label="W.settings.usage" :value="usage" :says="W.context.share(usage)" />
          </CardContent>
        </Card>
      </section>

      <section id="settings-section-you" data-testid="settings-section" class="flex scroll-mt-4 flex-col gap-4" aria-labelledby="settings-you">
        <div>
          <h2 id="settings-you" data-testid="settings-section-title" class="font-heading text-xl font-semibold" tabindex="-1">{{ W.settings.youHeading }}</h2>
          <p data-testid="settings-section-says" class="mt-1 text-sm text-muted-foreground">{{ W.settings.youSays }}</p>
        </div>
        <Card>
          <CardContent>
            <!-- Each row: its label, and its value or control at its end, or
                 under it where the two do not fit side by side. -->
            <dl data-testid="settings-user" class="flex min-h-target flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <dt class="text-base font-medium">{{ W.settings.user }}</dt>
              <dd class="min-w-0 wrap-anywhere"><bdi>{{ names?.user ?? '' }}</bdi></dd>
            </dl>
            <div class="flex min-h-target flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <span id="appearance-label" class="text-base font-medium">{{ W.settings.appearance }}</span>
              <RadioGroup data-testid="appearance" :model-value="appearance" aria-labelledby="appearance-label" @update:model-value="choose($event as Appearance)">
                <RadioGroupItem
                  v-for="choice in APPEARANCES"
                  :id="`appearance-${choice}`"
                  :key="choice"
                  :value="choice"
                  :aria-describedby="unkept ? 'appearance-unkept' : undefined"
                >{{ APPEARANCE_WORDS[choice] }}</RadioGroupItem>
              </RadioGroup>
            </div>
            <p v-if="unkept" id="appearance-unkept" data-testid="settings-says" class="text-sm text-muted-foreground" role="status">{{ W.settings.appearanceUnkept }}</p>
          </CardContent>

          <CardContent as="section" data-testid="settings-permissions" aria-labelledby="settings-permissions">
            <CardTitle id="settings-permissions" as="h3" data-testid="settings-sub">{{ W.settings.permissionsHeading }}</CardTitle>
            <CardHeader>
              <CardTitle as="h4" data-testid="settings-subheading">{{ W.settings.grants }}</CardTitle>
              <CardDescription as="p" data-testid="settings-says">{{ W.settings.grantsSay }}</CardDescription>
            </CardHeader>
            <FieldError v-if="sentence">{{ sentence }}</FieldError>
            <p v-if="reading && !loaded" data-testid="settings-says" class="text-sm text-muted-foreground" role="status">{{ W.settings.reading }}</p>
            <ItemGroup v-if="grants.length" data-testid="grants">
              <Item v-for="grant in grants" :key="grant.id ?? JSON.stringify(grant)" data-testid="grant" align="center">
                <ItemText data-testid="grant-words"><WordsText :words="grantWords(grant)" capital />.</ItemText>
                <ItemActions>
                  <Button data-testid="grant-remove" variant="outline" type="button" :disabled="!grant.id || removing[grant.id]" @click="remove(grant)">
                    {{ grant.id && removing[grant.id] ? W.settings.removing : W.settings.remove }}
                  </Button>
                </ItemActions>
              </Item>
            </ItemGroup>
            <p v-else-if="loaded" data-testid="settings-says" class="text-sm text-muted-foreground">{{ W.settings.none }}</p>

            <Switch
              data-testid="every-shell-command"
              :model-value="everyShell"
              aria-describedby="shell-warning shell-change"
              :aria-disabled="switching || !loaded ? 'true' : undefined"
              :aria-busy="switching ? 'true' : undefined"
              @update:model-value="toggle"
            >
              {{ W.settings.shell }}<template #state>{{ everyShell ? W.settings.on : W.settings.off }}</template>
            </Switch>
            <!-- The warning, always shown in full, and under it when a change
                 takes effect. -->
            <div data-testid="shell-risk" class="flex flex-col gap-4">
              <Alert variant="destructive" role="note">
                <TriangleAlertIcon />
                <AlertDescription><span id="shell-warning">{{ W.settings.risk }} {{ W.settings.checks }}</span></AlertDescription>
              </Alert>
              <p id="shell-change" class="text-sm text-muted-foreground">{{ W.settings.change }}</p>
            </div>
          </CardContent>
        </Card>
      </section>

      <section id="settings-section-log" data-testid="settings-section" class="flex scroll-mt-4 flex-col gap-4" aria-labelledby="settings-log">
        <div>
          <h2 id="settings-log" data-testid="settings-section-title" class="font-heading text-xl font-semibold" tabindex="-1">{{ W.settings.logHeading }}</h2>
          <p v-if="agent" data-testid="settings-section-says" class="mt-1 text-sm text-muted-foreground">{{ W.settings.logSays[0] }}<bdi>{{ agent }}</bdi>{{ W.settings.logSays[1] }}</p>
          <p v-else data-testid="settings-section-says" class="mt-1 text-sm text-muted-foreground">{{ W.settings.logSaysNoName }}</p>
        </div>
        <Button id="open-log" variant="outline" type="button" class="self-start" @click="emit('openLog')">{{ W.log.open }}</Button>
      </section>
    </div>
  </section>
</template>
