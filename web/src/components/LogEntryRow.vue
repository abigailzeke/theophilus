<script setup lang="ts">
// LogEntryRow: one log entry as one row. It shows the time, the level (as
// a word, for a warning or an error), the component, and one plain
// sentence of what happened, cut at three lines. Pressed, it opens to
// every field.
// Every string of an entry is hostile: LogText draws it as text, with
// every hidden and non-ASCII character marked, never as HTML, a link or a
// style. Theophilus marks in a field's value are drawn as marks.
import { computed, ref } from 'vue'
import { sentenceOf, type LogEntry } from '../lib/log'
import { clockTime, exactWhen, timeOf } from '../lib/when'
import { W } from '../lib/words'
import LogText from './LogText'
import WordsText from './WordsText'

const props = defineProps<{ entry: LogEntry }>()
const open = ref(false)

const date = computed(() => timeOf(props.entry.time))
const sentence = computed(() => sentenceOf(props.entry))
const part = computed(() => (Object.hasOwn(W.log.components, props.entry.component) ? W.log.components[props.entry.component] : null))
const level = computed(() => props.entry.level)
const levelWord = computed(() => (Object.hasOwn(W.log.levelWord, level.value) ? W.log.levelWord[level.value] : null))
const otherLevel = computed(() => !['debug', 'info', 'warning', 'error'].includes(level.value) && level.value !== '')
const last = computed(() => timeOf(props.entry.last_time))
const folded = computed(() => {
  if (props.entry.repeated <= 1) return null
  if (props.entry.last_time === null) return W.log.repeated(props.entry.repeated, null)
  return W.log.repeated(props.entry.repeated, last.value ? clockTime(last.value, undefined, false) : W.log.anUnknownTime)
})

// Every field as a label and a value. Values and field names from the
// entry are hostile text.
interface Row {
  key: string
  label: string
  // True when the label is a field name from the entry.
  named: boolean
  value: string
  // True when the value is a string from the entry.
  hostile: boolean
  // True when the value is a field's, which may hold Theophilus marks.
  marks: boolean
}
const rows = computed<Row[]>(() => {
  const entry = props.entry
  const rows: Row[] = []
  const add = (key: string, label: string, value: string, hostile: boolean) => rows.push({ key, label, named: false, value, hostile, marks: false })
  add('id', W.log.field.entry, String(entry.id), false)
  // An invalid time is shown as unknown, with the given text beside it.
  if (date.value) add('time', W.log.field.time, exactWhen(date.value), false)
  else {
    add('time', W.log.field.time, W.log.timeUnknown, false)
    if (entry.time !== '') add('timeGiven', W.log.field.timeGiven, entry.time, true)
  }
  add('part', W.log.field.part, entry.component, true)
  add('name', W.log.field.name, entry.name, true)
  add('level', W.log.field.level, entry.level, true)
  if (entry.message_id !== null) add('message', W.log.field.message, entry.message_id, true)
  if (entry.session !== null) add('session', W.log.field.session, entry.session, true)
  if (entry.task !== null) add('task', W.log.field.task, String(entry.task), false)
  if (entry.duration_ms !== null) add('took', W.log.field.took, W.log.took(entry.duration_ms), false)
  if (entry.outcome !== null) add('outcome', W.log.field.outcome, entry.outcome, true)
  if (folded.value) {
    add('repeated', W.log.field.repeated, folded.value, false)
    if (entry.last_time !== null && !last.value) add('lastGiven', W.log.field.lastGiven, entry.last_time, true)
  }
  entry.fields.forEach(([name, value], index) => {
    const hostile = typeof value === 'string'
    const shown = typeof value === 'boolean' ? (value ? W.log.yes : W.log.no) : String(value)
    rows.push({ key: `f${index}`, label: name, named: true, value: shown, hostile, marks: hostile })
  })
  return rows
})
</script>

<template>
  <li data-testid="log-entry-row" class="entry" :class="{ 'entry-warning': level === 'warning', 'entry-error': level === 'error', 'entry-open': open }">
    <button class="entry-head" type="button" :aria-expanded="open ? 'true' : 'false'" @click="open = !open">
      <span class="entry-meta">
        <time v-if="date" data-testid="entry-time" class="entry-time" :datetime="date.toISOString()">{{ clockTime(date) }}</time>
        <span v-else data-testid="entry-time" class="entry-time">{{ W.log.timeUnknown }}</span>
        <span v-if="levelWord" data-testid="entry-level" class="entry-level">{{ levelWord }}</span>
        <span v-else-if="otherLevel" data-testid="entry-level" class="entry-level"><LogText :text="level" one-line /></span>
        <span data-testid="entry-part" class="entry-part">
          <template v-if="part">{{ part }}</template>
          <LogText v-else :text="entry.component" one-line />
        </span>
        <span v-if="entry.repeated > 1" class="entry-repeated">{{ W.log.repeated(entry.repeated, null) }}</span>
      </span>
      <span data-testid="entry-says" class="entry-says"><WordsText :words="sentence" /></span>
    </button>
    <dl v-if="open" data-testid="entry-fields" class="entry-fields">
      <template v-for="row in rows" :key="row.key">
        <dt>
          <LogText v-if="row.named" :text="row.label" />
          <template v-else>{{ row.label }}</template>
        </dt>
        <dd>
          <LogText v-if="row.hostile" :text="row.value" :marks="row.marks" />
          <template v-else>{{ row.value }}</template>
        </dd>
      </template>
    </dl>
  </li>
</template>
