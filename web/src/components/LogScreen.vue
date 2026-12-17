<script setup lang="ts">
// LogScreen: everything Theophilus did, newest first under day headings.
// The level and the components to show are chosen above, in one row on a
// phone. Older pages load by a control, and newer entries are polled while
// the screen is in view. For one message, it shows that message's entries,
// oldest first.
// The screen is its own scroller, so it can keep the reader's place when
// newer entries arrive above.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { logStore } from '../app'
import type { Level } from '../lib/api'
import { LOG_POLL, PARTS, PART_KEYS, dayGroups, type About, type Near, type PartKey } from '../lib/log'
import { clockTime, dayKey, sessionWhen, timeOf } from '../lib/when'
import { W } from '../lib/words'
import LogEntryRow from './LogEntryRow.vue'

const props = defineProps<{ about: About | null }>()
const emit = defineEmits<{ whole: [] }>()

const state = logStore.state
const scroller = ref<HTMLElement | null>(null)
const title = ref<HTMLElement | null>(null)
const partsOpen = ref(false)
// Newer entries added above while the user was scrolled down.
const unseen = ref(0)
const now = ref(new Date())

// Within this many pixels of the top, the user counts as at the top.
const AT_TOP = 4

const LEVEL_ORDER: readonly Level[] = ['error', 'warning', 'info', 'debug']

function open() {
  unseen.value = 0
  partsOpen.value = false
  now.value = new Date()
  if (scroller.value) scroller.value.scrollTop = 0
  if (props.about) void logStore.openMessage(props.about)
  else void logStore.openAll()
  // Focus the heading, so keyboard and screen reader users start where the
  // screen does.
  void nextTick(() => title.value?.focus({ preventScroll: true }))
}
onMounted(open)
watch(() => props.about, open)

function chooseLevel(event: Event) {
  void logStore.setLevel((event.target as HTMLSelectElement).value as Level)
}

function togglePart(key: PartKey, event: Event) {
  const on = (event.target as HTMLInputElement).checked
  void logStore.setParts(on ? [...state.parts, key] : state.parts.filter((each) => each !== key))
}

interface Chip {
  key: string
  label: string
  remove: () => void
}
const chips = computed<Chip[]>(() => {
  const chips: Chip[] = []
  if (state.level !== 'info') chips.push({ key: 'level', label: W.log.levels[state.level], remove: () => void logStore.resetLevel() })
  if (state.parts.length && logStore.narrowed()) {
    for (const key of state.parts) chips.push({ key, label: W.log.parts[key], remove: () => void logStore.removePart(key) })
  }
  return chips
})

const narrowedView = computed(() => state.level === 'error' || state.level === 'warning' || logStore.narrowed())

// The held entries grouped by day, in held order.
const days = computed(() => dayGroups(state.entries, now.value))

const heading = computed(() => {
  const about = props.about
  if (!about) return W.log.title
  const date = timeOf(about.time)
  if (!date) return W.log.forMessage
  if (dayKey(date) === dayKey(now.value)) return W.log.forMessageAt(clockTime(date, undefined, false))
  return W.log.forMessageOf(sessionWhen(date.toISOString()))
})
const firstLine = computed(() => props.about?.text.split('\n')[0] ?? '')

const endSays = computed(() => {
  const oldest = timeOf(state.oldest)
  return oldest ? W.log.end(sessionWhen(oldest.toISOString())) : W.log.endNoTime
})

// Where the reader is: in the upper or the lower half of the held
// entries.
function near(): Near {
  const element = scroller.value
  if (!element) return 'top'
  return element.scrollTop + element.clientHeight / 2 < element.scrollHeight / 2 ? 'top' : 'bottom'
}

// Applies newer entries while the screen is in view. They are added above
// with the reader's place kept, and counted when the user is scrolled
// down.
async function placed(follow: (prepare: () => void) => Promise<number | 'top'>) {
  const element = scroller.value
  const before = { height: 0, top: 0, taken: false }
  const came = await follow(() => {
    if (!element) return
    before.height = element.scrollHeight
    before.top = element.scrollTop
    before.taken = true
  })
  if (!element) return
  if (came === 'top') {
    unseen.value = 0
    element.scrollTop = 0
    return
  }
  if (came > 0 && before.taken && before.top > AT_TOP) {
    await nextTick()
    element.scrollTop = before.top + (element.scrollHeight - before.height)
    unseen.value += came
  }
}

function follow() {
  if (document.visibilityState !== 'visible') return
  now.value = new Date()
  void placed((prepare) => logStore.follow(prepare, near()))
}

function tryAgain() {
  void placed((prepare) => logStore.tryAgain(prepare, near()))
}

// The pill's text: newer entries added above while the reader was down the
// list, plus those only counted, which are read when it is pressed.
const pill = computed(() => {
  if (state.begunAgain) return W.log.begunAgain
  const count = unseen.value + state.gapAbove
  if (state.manyAbove) return W.log.moreThan(count)
  return count > 0 ? W.log.newer(count) : null
})

function onScroll() {
  const element = scroller.value
  if (element && element.scrollTop <= AT_TOP) unseen.value = 0
}

// On a press of the pill: scroll to the top, and read the log from the top
// if entries above were only counted.
function toTop() {
  unseen.value = 0
  if (state.begunAgain || state.manyAbove || state.gapAbove > 0) void logStore.readTop()
  if (scroller.value) scroller.value.scrollTop = 0
}

let timer = 0
onMounted(() => {
  timer = window.setInterval(follow, LOG_POLL)
  document.addEventListener('visibilitychange', follow)
})
onBeforeUnmount(() => {
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', follow)
})
</script>

<template>
  <div ref="scroller" data-testid="log-screen" class="log-page" @scroll.passive="onScroll">
    <section data-testid="log" class="log" aria-labelledby="log-title">
      <div data-testid="log-head" class="log-head">
        <h1 id="log-title" ref="title" class="log-title" tabindex="-1">{{ heading }}</h1>
        <template v-if="about">
          <p data-testid="log-quote" class="log-quote"><bdi>{{ firstLine }}</bdi></p>
          <button data-variant="outline" class="button log-whole" type="button" @click="emit('whole')">{{ W.log.wholeLog }}</button>
          <p v-if="state.loaded && !state.complete" data-testid="log-older-left" class="log-dropped log-older-left" role="status">{{ W.log.olderNotShown }}</p>
        </template>
        <template v-else>
          <div data-testid="log-filters" class="log-filters">
            <label class="log-level-label" for="log-level">{{ W.log.level }}</label>
            <select id="log-level" class="log-level" :value="state.level" @change="chooseLevel">
              <option v-for="level in LEVEL_ORDER" :key="level" :value="level">{{ W.log.levels[level] }}</option>
            </select>
            <button
              data-testid="log-parts-button"
              data-variant="outline" class="button log-parts-button"
              type="button"
              aria-controls="log-parts"
              :aria-expanded="partsOpen ? 'true' : 'false'"
              @click="partsOpen = !partsOpen"
            >
              {{ W.log.partsButton }}
            </button>
          </div>
          <fieldset v-if="partsOpen" id="log-parts" class="log-parts" @keydown.esc="partsOpen = false">
            <legend class="log-parts-legend">{{ W.log.partsLegend }}</legend>
            <div data-testid="log-parts-quick" class="log-parts-quick">
              <button data-variant="outline" class="button" type="button" @click="logStore.setParts(PART_KEYS)">{{ W.log.everyPart }}</button>
              <button data-variant="outline" class="button" type="button" @click="logStore.setParts([])">{{ W.log.noPart }}</button>
            </div>
            <label v-for="part in PARTS" :key="part.key" data-testid="log-part" class="log-part">
              <input type="checkbox" :checked="state.parts.includes(part.key)" @change="togglePart(part.key, $event)" />
              <span>{{ W.log.parts[part.key] }}</span>
            </label>
            <button data-testid="log-parts-done" data-variant="default" class="button primary log-parts-done" type="button" @click="partsOpen = false">{{ W.log.done }}</button>
          </fieldset>
          <ul v-if="chips.length" data-testid="log-chips" class="log-chips" :aria-label="W.log.chips">
            <li v-for="chip in chips" :key="chip.key" data-testid="chip" class="chip">
              <span data-testid="chip-label" class="chip-label">{{ chip.label }}</span>
              <button class="chip-remove" type="button" :aria-label="W.log.remove(chip.label)" @click="chip.remove()">×</button>
            </li>
          </ul>
        </template>
        <p v-if="!about && state.dropped > 0" data-testid="log-dropped" class="log-dropped" role="status">{{ W.log.dropped(state.dropped) }}</p>
        <div v-if="state.failure" data-testid="log-failure" class="log-failure" role="alert">
          <p>{{ state.failure }}</p>
          <button data-variant="outline" class="button" type="button" @click="tryAgain">{{ W.tryAgain }}</button>
        </div>
      </div>

      <div data-testid="log-list" class="log-list">
        <div v-if="pill" class="log-pill-holder">
          <button data-testid="log-pill" class="log-pill" type="button" @click="toTop">{{ pill }}</button>
        </div>
        <p v-if="state.reading && !state.loaded" data-testid="log-says" class="log-says" role="status">{{ W.log.reading }}</p>
        <section v-for="day in days" :key="day.key" data-testid="log-day" class="log-day">
          <h2 v-if="day.label" data-testid="log-day-title" class="log-day-title">{{ day.label }}</h2>
          <ol data-testid="log-entries" class="entries">
            <LogEntryRow v-for="entry in day.entries" :key="entry.id" :entry="entry" />
          </ol>
        </section>
        <template v-if="state.loaded">
          <template v-if="about">
            <p v-if="!state.entries.length" data-testid="log-says" class="log-says">{{ W.log.messageNone }}</p>
          </template>
          <template v-else>
            <p v-if="!state.parts.length" data-testid="log-says" class="log-says">{{ W.log.noneChosen }}</p>
            <p v-else-if="!state.entries.length" data-testid="log-says" class="log-says">{{ narrowedView ? W.log.emptyFiltered : W.log.empty }}</p>
            <button v-else-if="state.before !== null" data-testid="log-older" data-variant="outline" class="button log-older" type="button" :disabled="state.olderBusy" @click="logStore.older()">
              {{ state.olderBusy ? W.log.olderBusy : W.log.older }}
            </button>
            <p v-else data-testid="log-end" class="log-says log-end">{{ endSays }}</p>
          </template>
        </template>
      </div>
    </section>
  </div>
</template>
