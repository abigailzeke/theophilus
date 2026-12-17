<script setup lang="ts">
// PermissionRequest: one permission request as PermissionDialog shows it,
// on one square panel read top to bottom:
// - a headline in plain words, from the tool;
// - the thing it acts on, whole, with every character made visible;
// - the agent's own description in a tile like its messages, beside its
//   portrait, which shows whose words they are;
// - for a file write, its first lines, and all of them on request;
// - what "Always allow" would save;
// - the time left, under a bar that drains as it runs out, and the
//   answers.
// "Deny" and "Allow" are always the same two buttons, of one size, in the
// same places, so an answer given by habit is never the widest. "Always
// allow" is never in their row, but beside what it would save. A shell
// request from a run started with "Allow all shell commands" on says so in
// one line, with why it offers no "Always allow", and nothing more.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Answer } from '../lib/api'
import { grantWords } from '../lib/grants'
import { describe, encodedHost, HEADLINE_ID, INERT_MS, inputOf, otherFields, preview, PREVIEW_LINES, splitUrl, text, THING_ID } from '../lib/requests'
import type { Shown } from '../lib/store'
import { markCount, visibleParts } from '../lib/visible'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import VisibleText from './VisibleText'
import WordsText from './WordsText'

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
// The bar over the time: full when this device first showed the request,
// and empty when its time is up.
const span = Math.max(1, Math.ceil((props.shown.deadline - props.now) / 1000))
const drained = computed(() => `${Math.min(100, (secondsLeft.value / span) * 100).toFixed(1)}%`)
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

// A file write's content: its first lines, and all of them on request.
const written = computed(() => preview(field('content') ?? ''))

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

// When the thing it acts on is taller than its box, "Allow" and "Always
// allow" wait until its end has been in view, and a line says how many
// lines are below. "Deny" never waits. The end counts as seen only while
// it is in view: its box scrolled to the end, and its bottom between the
// sheet's visible top and the answers. Jumping past it, with the End key,
// the scroll bar or a fling, does not count. Once seen, it stays seen.
const seen = ref(true)
const below = ref(0)
const past = ref(false)
const foot = ref<HTMLElement | null>(null)
function look() {
  const box = root.value?.querySelector<HTMLElement>('.thing-main')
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

<template>
  <div ref="root" data-testid="permission-request" class="request" @scroll.capture.passive="look">
    <div data-testid="request-body" class="request-body">
      <h2 :id="HEADLINE_ID" class="request-headline">
        <bdi>{{ agent }}</bdi> {{ W.request.asks }} <WordsText :words="described.asks" />.
      </h2>
      <p v-if="value('dangerouslyDisableSandbox') === true" data-testid="request-sandbox" class="request-warning request-sandbox">{{ W.request.sandbox }}</p>
      <p v-if="request.run_under_setting === true" data-testid="request-under-setting" class="request-fact request-under-setting">{{ W.request.underSetting }}</p>
      <p v-if="marks" data-testid="request-warning" class="request-warning">{{ W.request.marked(marks) }}</p>

      <template v-if="described.kind === 'shell'">
        <p data-testid="field-label" class="field-label">{{ W.request.command }}</p>
        <pre :id="THING_ID" class="thing thing-main"><VisibleText :text="field('command') ?? json" ascii /></pre>
        <p v-if="!seen" data-testid="thing-below" class="thing-below" role="status">{{ belowSays }}</p>
        <div v-if="field('description')" class="agent-says">
          <AgentPortrait :name="agent" size="request" />
          <p data-testid="agent-words" class="agent-words"><span data-testid="agent-words-label" class="visually-hidden">{{ W.request.agentsWords }}: </span><VisibleText :text="field('description') ?? ''" /></p>
        </div>
        <p v-if="value('run_in_background') === true" class="request-fact">{{ W.request.background }}</p>
        <p v-if="timeout !== null" class="request-fact">{{ W.request.timeout(timeout) }}</p>
      </template>

      <template v-else-if="described.kind === 'write' || described.kind === 'edit' || described.kind === 'read'">
        <p data-testid="field-label" class="field-label">{{ W.request.file }}</p>
        <pre :id="THING_ID" class="thing thing-main"><VisibleText :text="field('file_path') ?? json" ascii /></pre>
        <p v-if="!seen" data-testid="thing-below" class="thing-below" role="status">{{ belowSays }}</p>
        <template v-if="described.kind === 'write' && field('content') !== null">
          <p data-testid="field-label" class="field-label">{{ W.request.write }}</p>
          <pre data-testid="thing-first" class="thing thing-long thing-first"><VisibleText :text="written.first" /></pre>
          <details v-if="written.lines > PREVIEW_LINES" data-testid="thing-more" class="thing-more">
            <summary>{{ W.request.showAll(written.lines) }}</summary>
            <pre class="thing thing-long"><VisibleText :text="field('content') ?? ''" /></pre>
          </details>
        </template>
        <details v-if="described.kind === 'edit'" data-testid="thing-more" class="thing-more">
          <summary>{{ W.request.replace }}</summary>
          <p data-testid="field-label" class="field-label">{{ W.request.replaceOld }}</p>
          <pre class="thing thing-long"><VisibleText :text="field('old_string') ?? ''" /></pre>
          <p data-testid="field-label" class="field-label">{{ W.request.replaceNew }}</p>
          <pre class="thing thing-long"><VisibleText :text="field('new_string') ?? ''" /></pre>
          <p v-if="value('replace_all') === true" class="request-fact">{{ W.request.replaceAll }}</p>
        </details>
        <template v-if="described.kind === 'read'">
          <p v-if="value('offset') !== undefined" class="request-fact">{{ W.request.fromLine(String(value('offset'))) }}</p>
          <p v-if="value('limit') !== undefined" class="request-fact">{{ W.request.lines(String(value('limit'))) }}</p>
          <p v-if="value('pages') !== undefined" class="request-fact">{{ W.request.pages(String(value('pages'))) }}</p>
        </template>
      </template>

      <template v-else-if="described.kind === 'fetch'">
        <template v-if="url">
          <p data-testid="field-label" class="field-label">{{ W.request.host }}</p>
          <p data-testid="host" class="host"><VisibleText :text="url.host" ascii /></p>
          <p v-if="url.ip" data-testid="request-warning" class="request-warning">{{ url.loopback ? W.request.ipHere : W.request.ip }}</p>
          <template v-if="url.differs">
            <p data-testid="request-warning" class="request-warning">{{ url.written ? W.request.differs : W.request.noWrittenHost }}</p>
            <p v-if="url.written" data-testid="host-written" class="host host-written"><VisibleText :text="url.written.host" ascii /></p>
          </template>
          <p v-if="url.written?.userinfo" data-testid="request-warning" class="request-warning">{{ W.request.userinfo }}</p>
          <p v-if="encodedHost(url.host)" data-testid="request-warning" class="request-warning">{{ W.request.encoded }}</p>
        </template>
        <p v-else-if="field('url') !== null" data-testid="request-warning" class="request-warning">{{ W.request.unreadable }}</p>
        <p data-testid="field-label" class="field-label">{{ W.request.page }}</p>
        <pre v-if="url?.written" :id="THING_ID" class="thing thing-main"><span class="url-start"><VisibleText :text="url.written.start" ascii /></span><span
            v-if="url.written.userinfo"
            class="url-userinfo"
          ><VisibleText :text="url.written.userinfo" ascii /></span><strong class="url-host"><VisibleText :text="url.written.host" ascii /></strong><span
            class="url-rest"
          ><VisibleText :text="url.written.port + url.written.rest" ascii /></span></pre>
        <pre v-else :id="THING_ID" class="thing thing-main"><VisibleText :text="field('url') ?? json" ascii /></pre>
        <p v-if="!seen" data-testid="thing-below" class="thing-below" role="status">{{ belowSays }}</p>
        <div v-if="field('prompt')" class="agent-says">
          <AgentPortrait :name="agent" size="request" />
          <p data-testid="agent-words" class="agent-words"><span data-testid="agent-words-label" class="visually-hidden">{{ W.request.pagePrompt }}: </span><VisibleText :text="field('prompt') ?? ''" /></p>
        </div>
      </template>

      <template v-else-if="described.kind === 'search'">
        <p data-testid="field-label" class="field-label">{{ W.request.query }}</p>
        <pre :id="THING_ID" class="thing thing-main"><VisibleText :text="field('query') ?? json" /></pre>
        <p v-if="!seen" data-testid="thing-below" class="thing-below" role="status">{{ belowSays }}</p>
        <template v-if="list('allowed_domains').length">
          <p data-testid="field-label" class="field-label">{{ W.request.onlySites }}</p>
          <ul class="sites">
            <li v-for="(site, index) in list('allowed_domains')" :key="index"><code class="subject"><VisibleText :text="site" ascii /></code></li>
          </ul>
        </template>
        <template v-if="list('blocked_domains').length">
          <p data-testid="field-label" class="field-label">{{ W.request.notSites }}</p>
          <ul class="sites">
            <li v-for="(site, index) in list('blocked_domains')" :key="index"><code class="subject"><VisibleText :text="site" ascii /></code></li>
          </ul>
        </template>
      </template>

      <template v-else>
        <p data-testid="field-label" class="field-label">{{ W.request.input }}</p>
        <pre :id="THING_ID" class="thing thing-long thing-main"><VisibleText :text="json" /></pre>
        <p v-if="!seen" data-testid="thing-below" class="thing-below" role="status">{{ belowSays }}</p>
      </template>

      <template v-if="others.length">
        <p data-testid="field-label" class="field-label">{{ W.request.other }}</p>
        <dl data-testid="other-fields" class="other-fields">
          <template v-for="[name, given] in others" :key="name">
            <dt><VisibleText :text="name" ascii /></dt>
            <dd><VisibleText :text="given" /></dd>
          </template>
        </dl>
      </template>
    </div>

    <div ref="foot" data-testid="request-foot" :data-state="urgent ? 'urgent' : undefined" class="request-foot" :class="{ 'request-urgent': urgent }">
      <span data-testid="time-track" class="time-track" aria-hidden="true"><span data-testid="time-indicator" class="time-fill" :style="{ width: drained }"></span></span>
      <p v-if="shown.sentence" data-testid="request-sentence" class="request-sentence" role="alert">{{ shown.sentence }}</p>
      <p v-if="shown.answering" class="request-answering" role="status">{{ W.request.answering }}</p>
      <div data-testid="request-row" class="request-row">
        <p data-testid="request-meta" class="request-meta">
          <span data-testid="request-time" class="request-time">{{ timeSays }}</span>
          <span v-if="more" data-testid="request-more" class="request-more">{{ W.request.more(more) }}</span>
        </p>
        <div data-testid="request-answers" class="request-answers">
          <button data-testid="answer-deny" data-variant="outline" class="button answer-deny" type="button" :disabled="!armed || shown.answering" @pointerdown="down('deny')" @click="pressedOn($event, 'deny')">
            {{ W.request.deny }}
          </button>
          <button data-testid="answer-allow" data-variant="default" class="button primary answer-allow" type="button" :disabled="!armed || !seen || shown.answering" @pointerdown="down('allow')" @click="pressedOn($event, 'allow')">
            {{ W.request.allow }}
          </button>
        </div>
      </div>
    </div>

    <!-- After the answers in DOM order, so Tab reaches Deny and Allow
         first; drawn above them, with the body. -->
    <div v-if="shown.offered" data-testid="always-says" class="always-says">
      <p>{{ W.request.alwaysSaves }}</p>
      <ul>
        <li v-for="(grant, index) in request.grants" :key="index"><WordsText :words="grantWords(grant)" capital />.</li>
      </ul>
      <button data-testid="answer-always" data-variant="outline" class="button answer-always" type="button" :disabled="!armed || !seen || shown.answering" @pointerdown="down('always')" @click="pressedOn($event, 'always')">
        {{ W.request.always }}
      </button>
    </div>
    <p class="visually-hidden" aria-live="polite">{{ minuteSays }}</p>
    <p class="visually-hidden" role="alert">{{ expiredSays }}</p>
  </div>
</template>
