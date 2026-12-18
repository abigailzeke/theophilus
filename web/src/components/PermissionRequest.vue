<script setup lang="ts">
// PermissionRequest: one permission request as PermissionDialog shows it,
// on one raised panel read top to bottom, as A draws it: a sheet from the
// bottom edge on a phone, a dialog on a desktop.
// - the App's seal on its tile, and a headline in plain words, from the
//   tool;
// - the thing it acts on, whole, in a sunken well, with every character
//   made visible;
// - the agent's own description in a tile like its messages, beside its
//   portrait, which shows whose words they are;
// - for a file write, its first lines, and all of them on request;
// - what "Always allow" would save;
// - the time left, under a line that drains as it runs out, and the
//   answers.
// "Deny" and "Allow" are always the same two buttons, of one size, in the
// same places, so an answer given by habit is never the widest. "Always
// allow" is never in their row, but beside what it would save. A shell
// request from a run started with "Allow all shell commands" on says so in
// one line, with why it offers no "Always allow", and nothing more.
import { ChevronDownIcon, InfoIcon } from '@lucide/vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import type { Answer } from '../lib/api'
import { grantWords } from '../lib/grants'
import { describe, encodedHost, HEADLINE_ID, INERT_MS, inputOf, otherFields, preview, PREVIEW_LINES, splitUrl, text, THING_ID } from '../lib/requests'
import type { Shown } from '../lib/store'
import { markCount, visibleParts } from '../lib/visible'
import { W } from '../lib/words'
import AppSeal from './AppSeal.vue'
import Subject from './Subject'
import WordsText from './WordsText'

// A label of the App's over what it names, close above it.
const LABEL = '-mb-2 font-label text-label font-medium tracking-label text-muted-foreground'
// A well: what the request acts on, in monospace on the sunken fill, cut at
// eight lines of its words and its padding (46 of the spacing's steps), and
// scrolled inside.
const WELL = 'max-h-46 overflow-y-auto rounded-well border border-border-subtle bg-sunken p-3 font-mono text-sm whitespace-pre-wrap wrap-anywhere'
// What opens to show more: its words, and the chevron that turns as it
// opens.
const SUMMARY = 'inline-flex min-h-target cursor-pointer items-center gap-2 text-sm font-medium'
const CHEVRON = 'size-icon-sm shrink-0 text-muted-foreground transition-transform group-open/more:rotate-180 motion-reduce:transition-none'
// A host, the part of a URL a browser goes to.
const HOST = 'font-mono text-lg font-semibold break-all wrap-anywhere'

const props = defineProps<{ shown: Shown; more: number; agent: string; now: number }>()
const emit = defineEmits<{ answer: [answer: Answer] }>()

const request = computed(() => props.shown.request)
const described = computed(() => describe(request.value))
const input = computed(() => inputOf(request.value))
const field = (name: string) => text(input.value, name)
const value = (name: string) => input.value[name]

const url = computed(() => (field('url') !== null ? splitUrl(field('url') as string) : null))
const others = computed(() => otherFields(request.value))
const json = computed(() => JSON.stringify(request.value.input, null, 2) ?? String(request.value.input))
const list = (name: string): string[] => {
  const given = value(name)
  return Array.isArray(given) ? given.map((each) => (typeof each === 'string' ? each : JSON.stringify(each))) : []
}

// How many characters are marked across everything shown: hidden and
// non-ASCII ones in the thing it acts on, and hidden ones in every other
// text.
const marks = computed(() => {
  const strict = [field('command'), field('file_path'), field('url'), ...list('allowed_domains'), ...list('blocked_domains')]
  const loose = [field('description'), field('prompt'), field('content'), field('old_string'), field('new_string'), field('query')]
  let count = 0
  for (const each of strict) if (each !== null) count += markCount(visibleParts(each, { markNonAscii: true }))
  for (const each of loose) if (each !== null) count += markCount(visibleParts(each, { markNonAscii: false }))
  for (const [, given] of others.value) count += markCount(visibleParts(given, { markNonAscii: false }))
  if (described.value.kind === 'mcp' || described.value.kind === 'unknown') {
    count += markCount(visibleParts(json.value, { markNonAscii: false }))
  }
  return count
})

const secondsLeft = computed(() => Math.max(0, Math.ceil((props.shown.deadline - props.now) / 1000)))
// The line over the time: full when this device first showed the request,
// and empty when its time is up, as the share of a hundred, to a tenth.
const span = Math.max(1, Math.ceil((props.shown.deadline - props.now) / 1000))
const left = computed(() => Math.round(Math.min(100, (secondsLeft.value / span) * 100) * 10) / 10)
const timeSays = computed(() => {
  if (secondsLeft.value <= 0) return W.request.timeUp
  const minutes = Math.floor(secondsLeft.value / 60)
  const seconds = secondsLeft.value % 60
  return W.request.left(`${minutes}:${String(seconds).padStart(2, '0')}`)
})
// Under a minute, the time and its bar turn the App's danger red. The time
// is not a live region: screen readers are told once, politely, when a
// minute is left, and at once when it has expired.
const urgent = computed(() => secondsLeft.value < 60)
const minuteSays = computed(() => (secondsLeft.value > 0 && secondsLeft.value <= 60 ? W.request.oneMinute : ''))
const expiredSays = computed(() => (secondsLeft.value <= 0 ? W.request.timeUp : ''))

// A file write's content: its first lines, and all of them on request, in
// place of the first lines while they are open.
const written = computed(() => preview(field('content') ?? ''))
const whole = ref(false)
function toggled(event: Event) {
  whole.value = (event.target as HTMLDetailsElement).open
}

const timeout = computed(() => {
  const given = value('timeout')
  return typeof given === 'number' && given > 0 ? Math.round(given / 1000) : null
})

// The answers are inert, and look it, for INERT_MS after the shown request
// changes, so a press that began for something else answers nothing. The
// delay counts only while the page is visible. It restarts from the first
// frame drawn after the page becomes visible, so a request that arrived
// while it was hidden is inert for INERT_MS once seen.
const armed = ref(false)
let arming = 0
let frame = 0
function arm() {
  armed.value = false
  pressed = null
  window.clearTimeout(arming)
  window.cancelAnimationFrame?.(frame)
  if (document.visibilityState === 'hidden') return
  const start = () => {
    arming = window.setTimeout(() => {
      armed.value = true
    }, INERT_MS)
  }
  if (window.requestAnimationFrame) frame = window.requestAnimationFrame(start)
  else start()
}
function onVisibility() {
  if (document.visibilityState === 'visible') arm()
  else {
    armed.value = false
    window.clearTimeout(arming)
    window.cancelAnimationFrame?.(frame)
  }
}
onMounted(() => document.addEventListener('visibilitychange', onVisibility))
onBeforeUnmount(() => {
  window.clearTimeout(arming)
  window.cancelAnimationFrame?.(frame)
  document.removeEventListener('visibilitychange', onVisibility)
})

function live(given: Answer): boolean {
  return armed.value && !props.shown.answering && (given === 'deny' || seen.value)
}

function answer(given: Answer) {
  if (!live(given)) return
  emit('answer', given)
}

// A pointer press counts only if it went down on that answer after the
// answers were armed. A finger or mouse button that went down earlier, or
// elsewhere, and comes up on an answer answers nothing. A keyboard press
// has no pointer (event.detail is 0), and counts once the answers are
// armed.
let pressed: Answer | null = null
function down(given: Answer) {
  pressed = live(given) ? given : null
}
function pressedOn(event: MouseEvent, given: Answer) {
  const began = pressed
  pressed = null
  if (event.detail > 0 && began !== given) return
  answer(given)
}

// While the answers are inert, or an answer is on its way, every answer is
// disabled.
const inert = computed(() => !armed.value || props.shown.answering)

// When the thing it acts on is taller than its box, "Allow" and "Always
// allow" wait until its end has been in view, and a line says how many
// lines are below. "Deny" never waits. They wait held by aria-disabled, so
// that the keyboard and a screen reader still reach them, and the kit's
// Button refuses their press. The end counts as seen only while it is in
// view: its box scrolled to the end, and its bottom between the sheet's
// visible top and the answers. Jumping past it, with the End key, the
// scroll bar or a fling, does not count. Once seen, it stays seen.
const seen = ref(true)
const below = ref(0)
const past = ref(false)
const foot = ref<HTMLElement | null>(null)
// The thing it acts on: the box named THING_ID.
const thing = ref<HTMLElement | null>(null)
function look() {
  const box = thing.value
  const sheet = root.value
  if (!box || !sheet) return
  const boxRect = box.getBoundingClientRect()
  const sheetRect = sheet.getBoundingClientRect()
  const bottoms = [sheetRect.bottom, window.innerHeight]
  if (foot.value) bottoms.push(foot.value.getBoundingClientRect().top)
  const visibleBottom = Math.min(...bottoms)
  const visibleTop = Math.max(sheetRect.top, 0)
  const insideBox = Math.max(0, box.scrollHeight - box.clientHeight - box.scrollTop)
  const belowView = Math.max(0, boxRect.bottom - visibleBottom)
  const hidden = insideBox + belowView
  const above = boxRect.bottom < visibleTop - 1
  if (hidden <= 2 && !above) {
    seen.value = true
    below.value = 0
    past.value = false
    return
  }
  if (seen.value && lookedOnce) return
  seen.value = false
  past.value = above
  const line = parseFloat(window.getComputedStyle(box).lineHeight) || 20
  below.value = Math.max(1, Math.ceil(hidden / line))
}
const belowSays = computed(() => (past.value ? W.request.endAbove : W.request.below(below.value)))
let lookedOnce = false
function lookFirst() {
  lookedOnce = false
  seen.value = true
  look()
  lookedOnce = true
}
function onResize() {
  look()
}
onMounted(() => window.addEventListener('resize', onResize))
onBeforeUnmount(() => window.removeEventListener('resize', onResize))

// The sheet, which scrolls as a whole.
const root = ref<HTMLElement | null>(null)
function changed() {
  arm()
  void nextTick(lookFirst)
}
onMounted(changed)
watch(() => request.value.id, changed)
</script>

<script lang="ts">
import { ArrowDownIcon, ArrowUpIcon, CircleAlertIcon } from '@lucide/vue'
import { defineComponent, h } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import AgentPortrait from './AgentPortrait.vue'
import VisibleText from './VisibleText'

// A line of the App's about the request, in red, as a note: how what it
// acts on may differ from what it seems.
const RequestWarning = defineComponent((_, { slots }) => () =>
  h(Alert, { variant: 'destructive', role: 'note' }, () => [h(CircleAlertIcon, { strokeWidth: 1.75 }), h(AlertDescription, null, slots.default)]),
)

// The line under a thing taller than its box: how many lines are below,
// or that its end is above.
const ThingBelow = defineComponent({
  props: { past: { type: Boolean, required: true }, says: { type: String, required: true } },
  setup: (props) => () =>
    h('p', { 'data-testid': 'thing-below', class: '-mt-1 flex items-start gap-1.5 text-sm font-medium', role: 'status' }, [
      h(props.past ? ArrowUpIcon : ArrowDownIcon, { strokeWidth: 1.75, class: 'mt-0.5 size-icon-sm shrink-0 text-muted-foreground' }),
      h('span', props.says),
    ]),
})

// The agent's own words about the request, in its tile beside its
// portrait, which shows whose they are, under a label for screen readers.
const AgentSays = defineComponent({
  props: { agent: { type: String, required: true }, label: { type: String, required: true }, words: { type: String, required: true } },
  setup: (props) => () =>
    h('div', { class: 'flex items-start gap-2' }, [
      h(AgentPortrait, { name: props.agent, size: 'request' }),
      h('p', { 'data-testid': 'agent-words', class: 'min-w-0 rounded-tile rounded-tl-tile-tail border border-agent-tile-edge bg-agent-tile px-3 py-2 text-sm text-agent-tile-foreground wrap-anywhere' }, [
        h('span', { 'data-testid': 'agent-words-label', class: 'sr-only' }, `${props.label}: `),
        h(VisibleText, { text: props.words }),
      ]),
    ]),
})
</script>

<template>
  <div
    ref="root"
    data-testid="permission-request"
    class="flex max-h-[calc(var(--app-height,100dvh)-env(safe-area-inset-top)-var(--spacing)*4)] w-full flex-col overflow-y-auto overscroll-contain rounded-t-dialog bg-popover pr-[env(safe-area-inset-right)] pl-[env(safe-area-inset-left)] text-popover-foreground shadow-dialog *:shrink-0 md:rounded-dialog md:px-0 md:pointer-fine:max-h-[min(calc(var(--app-height,100dvh)-var(--spacing)*16),46rem)]"
    @scroll.capture.passive="look"
  >
    <div data-testid="request-body" class="order-1 flex flex-col gap-3 px-4 pt-5 pb-4 *:shrink-0 md:px-6 md:pointer-fine:pt-6">
      <div class="mb-1 flex items-start gap-3">
        <AppSeal tile />
        <h2 :id="HEADLINE_ID" class="min-w-0 pt-1 font-heading text-xl font-semibold wrap-anywhere">
          <bdi>{{ agent }}</bdi> {{ W.request.asks }} <WordsText :words="described.asks" />.
        </h2>
      </div>
      <RequestWarning v-if="value('dangerouslyDisableSandbox') === true" data-testid="request-sandbox">{{ W.request.sandbox }}</RequestWarning>
      <Alert v-if="request.run_under_setting === true" data-testid="request-under-setting" variant="quiet" role="note">
        <InfoIcon :stroke-width="1.75" /><AlertDescription>{{ W.request.underSetting }}</AlertDescription>
      </Alert>
      <RequestWarning v-if="marks" data-testid="request-warning">{{ W.request.marked(marks) }}</RequestWarning>

      <template v-if="described.kind === 'shell'">
        <p data-testid="field-label" :class="LABEL">{{ W.request.command }}</p>
        <pre :id="THING_ID" ref="thing" :class="WELL"><VisibleText :text="field('command') ?? json" ascii /></pre>
        <ThingBelow v-if="!seen" :past="past" :says="belowSays" />
        <AgentSays v-if="field('description')" :agent="agent" :label="W.request.agentsWords" :words="field('description') ?? ''" />
        <p v-if="value('run_in_background') === true" class="text-sm">{{ W.request.background }}</p>
        <p v-if="timeout !== null" class="text-sm">{{ W.request.timeout(timeout) }}</p>
      </template>

      <template v-else-if="described.kind === 'write' || described.kind === 'edit' || described.kind === 'read'">
        <p data-testid="field-label" :class="LABEL">{{ W.request.file }}</p>
        <pre :id="THING_ID" ref="thing" :class="WELL"><VisibleText :text="field('file_path') ?? json" ascii /></pre>
        <ThingBelow v-if="!seen" :past="past" :says="belowSays" />
        <template v-if="described.kind === 'write' && field('content') !== null">
          <p data-testid="field-label" :class="LABEL">{{ W.request.write }}</p>
          <pre v-show="!whole" data-testid="thing-first" :class="WELL"><VisibleText :text="written.first" /></pre>
          <details v-if="written.lines > PREVIEW_LINES" data-testid="thing-more" class="group/more -mt-1" @toggle="toggled">
            <summary :class="SUMMARY">{{ W.request.showAll(written.lines) }}<ChevronDownIcon :stroke-width="1.75" :class="CHEVRON" /></summary>
            <pre :class="WELL"><VisibleText :text="field('content') ?? ''" /></pre>
          </details>
        </template>
        <details v-if="described.kind === 'edit'" data-testid="thing-more" class="group/more -mt-1 space-y-3">
          <summary :class="SUMMARY">{{ W.request.replace }}<ChevronDownIcon :stroke-width="1.75" :class="CHEVRON" /></summary>
          <p data-testid="field-label" :class="LABEL">{{ W.request.replaceOld }}</p>
          <pre :class="WELL"><VisibleText :text="field('old_string') ?? ''" /></pre>
          <p data-testid="field-label" :class="LABEL">{{ W.request.replaceNew }}</p>
          <pre :class="WELL"><VisibleText :text="field('new_string') ?? ''" /></pre>
          <p v-if="value('replace_all') === true" class="text-sm">{{ W.request.replaceAll }}</p>
        </details>
        <template v-if="described.kind === 'read'">
          <p v-if="value('offset') !== undefined" class="text-sm">{{ W.request.fromLine(String(value('offset'))) }}</p>
          <p v-if="value('limit') !== undefined" class="text-sm">{{ W.request.lines(String(value('limit'))) }}</p>
          <p v-if="value('pages') !== undefined" class="text-sm">{{ W.request.pages(String(value('pages'))) }}</p>
        </template>
      </template>

      <template v-else-if="described.kind === 'fetch'">
        <template v-if="url">
          <p data-testid="field-label" :class="LABEL">{{ W.request.host }}</p>
          <p data-testid="host" :class="HOST"><VisibleText :text="url.host" ascii /></p>
          <RequestWarning v-if="url.ip" data-testid="request-warning">{{ url.loopback ? W.request.ipHere : W.request.ip }}</RequestWarning>
          <template v-if="url.differs">
            <RequestWarning data-testid="request-warning">{{ url.written ? W.request.differs : W.request.noWrittenHost }}</RequestWarning>
            <p v-if="url.written" data-testid="host-written" :class="HOST"><VisibleText :text="url.written.host" ascii /></p>
          </template>
          <RequestWarning v-if="url.written?.userinfo" data-testid="request-warning">{{ W.request.userinfo }}</RequestWarning>
          <RequestWarning v-if="encodedHost(url.host)" data-testid="request-warning">{{ W.request.encoded }}</RequestWarning>
        </template>
        <RequestWarning v-else-if="field('url') !== null" data-testid="request-warning">{{ W.request.unreadable }}</RequestWarning>
        <p data-testid="field-label" :class="LABEL">{{ W.request.page }}</p>
        <pre v-if="url?.written" :id="THING_ID" ref="thing" :class="WELL"><span class="text-muted-foreground"><VisibleText :text="url.written.start" ascii /></span><span
            v-if="url.written.userinfo"
            class="text-destructive line-through"
          ><VisibleText :text="url.written.userinfo" ascii /></span><strong class="rounded-xs bg-primary-subtle px-0.5 font-semibold text-foreground"><VisibleText :text="url.written.host" ascii /></strong><span
            class="text-muted-foreground"
          ><VisibleText :text="url.written.port + url.written.rest" ascii /></span></pre>
        <pre v-else :id="THING_ID" ref="thing" :class="WELL"><VisibleText :text="field('url') ?? json" ascii /></pre>
        <ThingBelow v-if="!seen" :past="past" :says="belowSays" />
        <AgentSays v-if="field('prompt')" :agent="agent" :label="W.request.pagePrompt" :words="field('prompt') ?? ''" />
      </template>

      <template v-else-if="described.kind === 'search'">
        <p data-testid="field-label" :class="LABEL">{{ W.request.query }}</p>
        <pre :id="THING_ID" ref="thing" :class="WELL"><VisibleText :text="field('query') ?? json" /></pre>
        <ThingBelow v-if="!seen" :past="past" :says="belowSays" />
        <template v-if="list('allowed_domains').length">
          <p data-testid="field-label" :class="LABEL">{{ W.request.onlySites }}</p>
          <ul class="space-y-1.5 text-sm">
            <li v-for="(site, index) in list('allowed_domains')" :key="index"><Subject :text="site" /></li>
          </ul>
        </template>
        <template v-if="list('blocked_domains').length">
          <p data-testid="field-label" :class="LABEL">{{ W.request.notSites }}</p>
          <ul class="space-y-1.5 text-sm">
            <li v-for="(site, index) in list('blocked_domains')" :key="index"><Subject :text="site" /></li>
          </ul>
        </template>
      </template>

      <template v-else>
        <p data-testid="field-label" :class="LABEL">{{ W.request.input }}</p>
        <pre :id="THING_ID" ref="thing" :class="WELL"><VisibleText :text="json" /></pre>
        <ThingBelow v-if="!seen" :past="past" :says="belowSays" />
      </template>

      <template v-if="others.length">
        <p data-testid="field-label" :class="LABEL">{{ W.request.other }}</p>
        <dl data-testid="other-fields" class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2.5 gap-y-1 font-mono text-sm">
          <template v-for="[name, given] in others" :key="name">
            <dt class="font-semibold wrap-anywhere"><VisibleText :text="name" ascii /></dt>
            <dd class="break-all wrap-anywhere"><VisibleText :text="given" /></dd>
          </template>
        </dl>
      </template>
    </div>

    <div ref="foot" data-testid="request-foot" :data-state="urgent ? 'urgent' : undefined" class="sticky bottom-0 z-1 order-3 bg-popover pb-[calc(env(safe-area-inset-bottom)+var(--spacing)*4)] md:pb-4 md:pointer-fine:pb-5">
      <svg data-testid="time-track" viewBox="0 0 100 3" preserveAspectRatio="none" class="block h-0.75 w-full" aria-hidden="true" focusable="false">
        <rect width="100" height="3" class="fill-meter-track" />
        <rect data-testid="time-indicator" :width="left" height="3" :class="urgent ? 'fill-destructive' : 'fill-meter'" />
      </svg>
      <div class="flex flex-col gap-3 px-4 pt-3 md:px-6 md:pointer-fine:pt-4">
        <FieldError v-if="shown.sentence" data-testid="request-sentence">{{ shown.sentence }}</FieldError>
        <p v-if="shown.answering" class="text-sm text-muted-foreground" role="status">{{ W.request.answering }}</p>
        <div data-testid="request-row" class="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <p data-testid="request-meta" class="flex flex-wrap justify-between gap-x-3 gap-y-0.5 text-xs text-muted-foreground tabular-nums md:flex-col">
            <span data-testid="request-time" :class="{ 'font-medium text-destructive': urgent }">{{ timeSays }}</span>
            <span v-if="more" data-testid="request-more">{{ W.request.more(more) }}</span>
          </p>
          <div data-testid="request-answers" class="grid grid-cols-2 gap-2">
            <Button data-testid="answer-deny" variant="outline" size="tall" class="md:min-w-30" type="button" :disabled="inert" @pointerdown="down('deny')" @click="pressedOn($event, 'deny')">
              {{ W.request.deny }}
            </Button>
            <Button data-testid="answer-allow" variant="default" size="tall" class="md:min-w-30" type="button" :disabled="inert" :aria-disabled="seen ? undefined : 'true'" @pointerdown="down('allow')" @click="pressedOn($event, 'allow')">
              {{ W.request.allow }}
            </Button>
          </div>
        </div>
      </div>
    </div>

    <!-- After the answers in DOM order, so Tab reaches Deny and Allow
         first; drawn above them, with the body. -->
    <div v-if="shown.offered" data-testid="always-says" class="order-2 mx-4 mb-4 flex flex-col gap-2 rounded-md border px-4 pt-3 pb-4 text-sm md:mx-6 md:pointer-fine:mb-5">
      <p class="text-muted-foreground">{{ W.request.alwaysSaves }}</p>
      <ul class="space-y-1.5">
        <li v-for="(grant, index) in request.grants" :key="index"><WordsText data-testid="always-grant-words" :words="grantWords(grant)" capital />.</li>
      </ul>
      <Button data-testid="answer-always" variant="outline" type="button" :disabled="inert" :aria-disabled="seen ? undefined : 'true'" @pointerdown="down('always')" @click="pressedOn($event, 'always')">
        {{ W.request.always }}
      </Button>
    </div>
    <p class="sr-only" aria-live="polite">{{ minuteSays }}</p>
    <p class="sr-only" role="alert">{{ expiredSays }}</p>
  </div>
</template>
