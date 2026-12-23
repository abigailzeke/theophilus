<script setup lang="ts">
// LogEntryRow: one log entry as one row of the log's list. It shows the
// time, the level (as a word, for a warning or an error), the component,
// and one plain sentence of what happened, cut at three lines. Pressed, it
// opens to every field, with what went wrong in words, and never by the name
// the server records it by.
// Every string of an entry is hostile: LogText draws it as text, with
// every hidden and non-ASCII character marked, never as HTML, a link or a
// style. Theophilus marks in a field's value are drawn as marks.
// Its head is the trigger, and its fields, in a sunken well under it, what
// the trigger opens. A row has no fill, so the ring of a head focused by
// the keyboard is drawn inside it, round its corners, where the list's
// edge and the rows round it leave it whole.
import { computed, ref } from 'vue'
import { Badge } from '@/components/ui/badge'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Item } from '@/components/ui/item'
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
  // What went wrong is said in words, never by the name of its class.
  const outcome = entry.outcome !== null ? W.log.failureWords(entry.outcome) : null
  if (entry.outcome !== null) add('outcome', W.log.field.outcome, outcome ?? entry.outcome, outcome === null)
  if (folded.value) {
    add('repeated', W.log.field.repeated, folded.value, false)
    if (entry.last_time !== null && !last.value) add('lastGiven', W.log.field.lastGiven, entry.last_time, true)
  }
  entry.fields.forEach(([name, value], index) => {
    const failed = name === 'error' && typeof value === 'string' ? W.log.failureWords(value) : null
    const hostile = typeof value === 'string' && failed === null
    const shown = failed ?? (typeof value === 'boolean' ? (value ? W.log.yes : W.log.no) : String(value))
    rows.push({ key: `f${index}`, label: name, named: true, value: shown, hostile, marks: hostile })
  })
  return rows
})
</script>

<template>
  <Collapsible v-model:open="open" as-child>
    <Item data-testid="log-entry-row" class="gap-y-0 py-0">
      <CollapsibleTrigger as-child>
        <button
          data-testid="entry-head"
          type="button"
          class="grid min-h-target w-full grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 rounded-card py-3 pr-3 pl-4 text-left focus-visible:-outline-offset-3"
        >
          <span data-testid="entry-meta" class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground tabular-nums">
            <time v-if="date" data-testid="entry-time" :datetime="date.toISOString()">{{ clockTime(date) }}</time>
            <span v-else data-testid="entry-time">{{ W.log.timeUnknown }}</span>
            <Badge v-if="levelWord" data-testid="entry-level" :variant="level === 'error' ? 'destructive' : 'warning'">{{ levelWord }}</Badge>
            <span v-else-if="otherLevel" data-testid="entry-level" class="min-w-0 wrap-anywhere"><LogText :text="level" one-line /></span>
            <span data-testid="entry-part" class="min-w-0 font-semibold wrap-anywhere">
              <template v-if="part">{{ part }}</template>
              <LogText v-else :text="entry.component" one-line />
            </span>
            <span v-if="entry.repeated > 1" data-testid="entry-repeated" class="font-semibold">{{ W.log.repeated(entry.repeated, null) }}</span>
          </span>
          <span data-testid="entry-says" class="col-start-1 text-sm wrap-anywhere" :class="{ 'line-clamp-3': !open }"><WordsText :words="sentence" /></span>
          <CollapsibleChevron class="col-start-2 row-span-2 row-start-1 self-center text-muted-foreground" />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent as-child>
        <dl data-testid="entry-fields" class="mr-3 mb-3 ml-4 grid w-full grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 rounded-well bg-sunken p-3 text-sm">
          <template v-for="row in rows" :key="row.key">
            <dt class="max-w-36 text-muted-foreground wrap-anywhere">
              <LogText v-if="row.named" :text="row.label" />
              <template v-else>{{ row.label }}</template>
            </dt>
            <dd class="min-w-0 font-mono text-[0.875em] wrap-anywhere">
              <LogText v-if="row.hostile" :text="row.value" :marks="row.marks" />
              <template v-else>{{ row.value }}</template>
            </dd>
          </template>
        </dl>
      </CollapsibleContent>
    </Item>
  </Collapsible>
</template>
