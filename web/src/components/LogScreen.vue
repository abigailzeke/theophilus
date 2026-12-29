<script setup lang="ts">
// LogScreen: everything Theophilus did, newest first under day headings.
// The level and the components to show are chosen above, in one row on a
// phone. Older pages load by a control, and newer entries are polled while
// the screen is in view. For one message, it shows that message's entries,
// oldest first.
// The screen is its own scroller, so it can keep the reader's place when
// newer entries arrive above, and the browser's own anchoring is off.
import { CircleAlertIcon, TriangleAlertIcon } from '@lucide/vue'
import { unrefElement } from '@vueuse/core'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Chip, ChipRemove } from '@/components/ui/chip'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Field, FieldLabel, FieldLegend } from '@/components/ui/field'
import { ItemGroup } from '@/components/ui/item'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { logStore } from '../app'
import type { Level } from '../lib/api'
import { LOG_POLL, PARTS, PART_KEYS, dayGroups, type About, type Near, type PartKey } from '../lib/log'
import { firstLine } from '../lib/markdown'
import { clockTime, dayKey, sessionWhen, timeOf } from '../lib/when'
import { W } from '../lib/words'
import LogEntryRow from './LogEntryRow.vue'

const props = defineProps<{ about: About | null }>()
const emit = defineEmits<{ whole: [] }>()

const state = logStore.state
const scroller = ref<HTMLElement | null>(null)
const title = ref<HTMLElement | null>(null)
const partsOpen = ref(false)
const partsButton = useTemplateRef<InstanceType<typeof Button>>('partsButton')
// Newer entries added above while the user was scrolled down.
const unseen = ref(0)
const now = ref(new Date())

// Within this many pixels of the top, the user counts as at the top.
const AT_TOP = 4

const LEVEL_ORDER: readonly Level[] = ['error', 'warning', 'info', 'debug']

// A line the App says in place of the list or at its end.
const SAYS = 'text-center text-sm text-muted-foreground'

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

// Whether what the select gave is one of the levels it offers.
const isLevel = (value: unknown): value is Level => LEVEL_ORDER.some((level) => level === value)

function chooseLevel(level: Level) {
  void logStore.setLevel(level)
}

// Closing the filter by Done or by Escape puts the focus back on
// Components, which opened it, where it would otherwise fall to the page.
function closeParts() {
  partsOpen.value = false
  unrefElement(partsButton)?.focus()
}

function togglePart(key: PartKey, on: boolean | 'indeterminate') {
  void logStore.setParts(on === true ? [...state.parts, key] : state.parts.filter((each) => each !== key))
}

// A choice in force that narrows the log, drawn as a chip.
interface Narrowing {
  key: string
  label: string
  remove: () => void
}
const chips = computed<Narrowing[]>(() => {
  const chips: Narrowing[] = []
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
const said = computed(() => (props.about ? firstLine(props.about.text) : ''))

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
  <div ref="scroller" data-testid="log-screen" class="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain [overflow-anchor:none]" @scroll.passive="onScroll">
    <section
      data-testid="log"
      class="mx-auto w-full max-w-column min-w-0 pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-[calc(env(safe-area-inset-bottom)+--spacing(8))] pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16"
      aria-labelledby="log-title"
    >
      <div data-testid="log-head" class="flex flex-col gap-3">
        <h1 id="log-title" ref="title" class="font-heading text-2xl font-semibold wrap-anywhere md:pointer-fine:text-3xl" tabindex="-1">{{ heading }}</h1>
        <template v-if="about">
          <p data-testid="log-quote" class="line-clamp-2 border-l-2 border-border pl-3 text-muted-foreground wrap-anywhere"><bdi>{{ said }}</bdi></p>
          <Button variant="outline" type="button" class="self-start" @click="emit('whole')">{{ W.log.wholeLog }}</Button>
          <Alert v-if="state.loaded && !state.complete" data-testid="log-older-left" variant="warning" role="status" class="mt-1">
            <TriangleAlertIcon />
            <AlertDescription>{{ W.log.olderNotShown }}</AlertDescription>
          </Alert>
        </template>
        <template v-else>
          <!-- Components opens the filter of the parts under the row. -->
          <Collapsible v-model:open="partsOpen" class="flex flex-col gap-3">
            <div data-testid="log-filters" class="flex flex-wrap items-center gap-2">
              <Field orientation="horizontal" class="min-w-0 grow basis-48 md:w-auto md:grow-0 md:basis-auto">
                <FieldLabel for="log-level">{{ W.log.level }}</FieldLabel>
                <NativeSelect id="log-level" size="sm" class="md:max-w-64" :model-value="state.level" @update:model-value="(value) => { if (isLevel(value)) chooseLevel(value) }">
                  <NativeSelectOption v-for="level in LEVEL_ORDER" :key="level" :value="level">{{ W.log.levels[level] }}</NativeSelectOption>
                </NativeSelect>
              </Field>
              <CollapsibleTrigger as-child>
                <Button ref="partsButton" data-testid="log-parts-button" variant="outline" type="button">
                  {{ W.log.partsButton }}
                  <CollapsibleChevron />
                </Button>
              </CollapsibleTrigger>
            </div>
            <!-- What Components opens is the group of the parts itself, a
                 fieldset named by its legend, drawn by the card, with no
                 hairline between what it holds. Its legend is floated, so
                 that it stands inside the card's edge as the board draws
                 it, not across it. -->
            <CollapsibleContent id="log-parts" as-child>
              <Card as="fieldset" class="min-w-0 divide-y-0 p-4" @keydown.esc="closeParts">
                <FieldLegend class="float-left w-full">{{ W.log.partsLegend }}</FieldLegend>
                <div data-testid="log-parts-quick" class="flex flex-wrap gap-2">
                  <Button variant="outline" type="button" @click="logStore.setParts(PART_KEYS)">{{ W.log.everyPart }}</Button>
                  <Button variant="outline" type="button" @click="logStore.setParts([])">{{ W.log.noPart }}</Button>
                </div>
                <div class="mt-2 mb-3 grid gap-x-6 md:grid-cols-3">
                  <label v-for="part in PARTS" :key="part.key" data-testid="log-part" class="flex min-h-target cursor-pointer items-center gap-3">
                    <Checkbox :model-value="state.parts.includes(part.key)" @update:model-value="togglePart(part.key, $event)" />
                    <span data-testid="log-part-words">{{ W.log.parts[part.key] }}</span>
                  </label>
                </div>
                <Button data-testid="log-parts-done" variant="default" type="button" class="self-end" @click="closeParts">{{ W.log.done }}</Button>
              </Card>
            </CollapsibleContent>
          </Collapsible>
          <ul v-if="chips.length" data-testid="log-chips" class="flex flex-wrap gap-2" :aria-label="W.log.chips">
            <Chip v-for="chip in chips" :key="chip.key" as="li" data-testid="chip">
              <span data-testid="chip-label">{{ chip.label }}</span>
              <ChipRemove :aria-label="W.log.remove(chip.label)" @click="chip.remove()" />
            </Chip>
          </ul>
        </template>
        <Alert v-if="!about && state.dropped > 0" data-testid="log-dropped" variant="warning" role="status" class="mt-1">
          <TriangleAlertIcon />
          <AlertDescription>{{ W.log.dropped(state.dropped) }}</AlertDescription>
        </Alert>
        <Alert v-if="state.failure" data-testid="log-failure" variant="destructive" role="alert" class="mt-1">
          <CircleAlertIcon />
          <AlertDescription>{{ state.failure }}</AlertDescription>
          <AlertAction><Button variant="outline" type="button" @click="tryAgain">{{ W.tryAgain }}</Button></AlertAction>
        </Alert>
      </div>

      <!-- Its own block formatting context, so that no margin inside
           collapses through its top, and the pill appearing above the first
           day moves nothing. -->
      <div data-testid="log-list" class="relative flow-root min-w-0">
        <!-- The pill sits over the list at the top of the screen and takes
             no room, so its appearing moves nothing. -->
        <div v-if="pill" class="sticky top-0 z-1 flex h-0 justify-center">
          <Button data-testid="log-pill" variant="default" type="button" class="mt-2 shadow-card" @click="toTop">{{ pill }}</Button>
        </div>
        <p v-if="state.reading && !state.loaded" data-testid="log-says" :class="['mt-6', SAYS]" role="status">{{ W.log.reading }}</p>
        <section v-for="day in days" :key="day.key" data-testid="log-day" class="mt-6">
          <h2 v-if="day.label" data-testid="log-day-title" class="mb-2 text-xs font-semibold">{{ day.label }}</h2>
          <Card>
            <ItemGroup as="ol" data-testid="log-entries">
              <LogEntryRow v-for="entry in day.entries" :key="entry.id" :entry="entry" />
            </ItemGroup>
          </Card>
        </section>
        <template v-if="state.loaded">
          <template v-if="about">
            <p v-if="!state.entries.length" data-testid="log-says" :class="['mt-6', SAYS]">{{ W.log.messageNone }}</p>
          </template>
          <template v-else>
            <p v-if="!state.parts.length" data-testid="log-says" :class="['mt-6', SAYS]">{{ W.log.noneChosen }}</p>
            <p v-else-if="!state.entries.length" data-testid="log-says" :class="['mt-6', SAYS]">{{ narrowedView ? W.log.emptyFiltered : W.log.empty }}</p>
            <div v-else-if="state.before !== null" class="mt-4 flex justify-center">
              <Button data-testid="log-older" variant="outline" type="button" :disabled="state.olderBusy" @click="logStore.older()">
                {{ state.olderBusy ? W.log.olderBusy : W.log.older }}
              </Button>
            </div>
            <p v-else data-testid="log-end" :class="['mt-4', SAYS]">{{ endSays }}</p>
          </template>
        </template>
      </div>
    </section>
  </div>
</template>
