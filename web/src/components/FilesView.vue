<script setup lang="ts">
// FilesView: the Files view, a view of the frame of its own, where the
// files the agent has written under outputs/ in the Workspace are listed,
// newest first, under the day each was last changed, in the column the
// log is drawn in: its title, then the list, each file a row (FileRow) of
// a card, as the log's entries are drawn. More files than one page holds
// are reached by a control at the list's foot, as the conversation reaches
// its earlier messages.
//
// It knows of the App only what it is given: the list (lib/outputs.ts),
// which reads a page and deletes a file through the one function given it
// for each, and which the App reads again at each notice that the files may
// have changed. A file opens
// as a card opens it, by lib/open.ts, the viewer and the reader being the
// App's, which it is asked to open (`view`, `read`), with the row's link
// that asked, so that the way back finds it again (standingOf(),
// backToRow()).
//
// While the first page arrives it says so beside the spinner; when it could
// not be read it says so, with a way to read it again; and with no file
// yet it says what will appear here. Each outcome is said in one container
// that stays, a status; a failure is an alert of its own. The view opens
// with the focus on its title, so that keyboard and screen reader users
// start where the screen does.
//
// One question at a time asks before a file is deleted (FileRow), with the
// focus on its Delete as it opens, and back on the row's control as it is
// put away. While a file is being deleted the focus stays where it is, every
// row's control is held, and Escape does nothing. Deleted, or found gone,
// the row leaves the list, and the focus moves to the next row, to the one
// before where it was the last, or to the sentence of an empty list. Not
// deleted, the row stays, and its question says why, with the focus on its
// Retry. Nothing is held for a reply being written.
import { CircleAlertIcon } from '@lucide/vue'
import { useEventListener } from '@vueuse/core'
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { FieldError } from '@/components/ui/field'
import { ItemGroup } from '@/components/ui/item'
import { Spinner } from '@/components/ui/spinner'
import type { AttachedFile } from '../lib/files'
import { outputDays, type Deletion, type Output, type Outputs, type RowStanding } from '../lib/outputs'
import { dayKey, dayLabel } from '../lib/when'
import { W } from '../lib/words'
import FileRow from './FileRow.vue'

const props = defineProps<{ list: Outputs }>()
const emit = defineEmits<{ view: [file: AttachedFile]; read: [file: AttachedFile, link: HTMLElement] }>()

const TITLE_ID = 'files-title'

const state = props.list.state
const scroller = ref<HTMLElement | null>(null)
const title = ref<HTMLElement | null>(null)
const empty = ref<HTMLElement | null>(null)

const shown = computed(() => state.phase === 'shown')
// Each day is named from today, as it is whenever the list changes.
const days = computed(() => outputDays(state.outputs, (date) => dayKey(date)).map((day) => ({ ...day, label: dayLabel(day.outputs[0].changed, new Date(), W.outputs) })))

onMounted(() => title.value?.focus({ preventScroll: true }))

function retry() {
  props.list.retry()
  title.value?.focus({ preventScroll: true })
}

// Where a file's link stood when a file was opened from it, and the way
// back to it: the row stands again where it stood, with the focus on its
// link; or, where it is no longer listed, the view's title has it.
function standingOf(link: HTMLElement): RowStanding {
  return { output: link.dataset.output ?? '', top: link.getBoundingClientRect().top }
}
function backToRow({ output, top }: RowStanding) {
  void nextTick(() => {
    const element = scroller.value
    const link = [...(element?.querySelectorAll<HTMLElement>('[data-output]') ?? [])].find((each) => each.dataset.output === output)
    if (!element || !link) return title.value?.focus({ preventScroll: true })
    element.scrollTop += link.getBoundingClientRect().top - top
    link.focus({ preventScroll: true })
  })
}
defineExpose({ standingOf, backToRow })

// The rows drawn, by their files' IDs, which take the focus.
const rows = new Map<string, InstanceType<typeof FileRow>>()
function hold(output: Output, row: unknown) {
  if (row) rows.set(output.id, row as InstanceType<typeof FileRow>)
  else rows.delete(output.id)
}

// Deleting: the one question open, the file being deleted, and why each
// file was not.
const asking = ref<string | null>(null)
const deleting = ref<string | null>(null)
const failures = reactive<Record<string, string>>({})
const SAID: Record<Exclude<Deletion, 'deleted'>, (name: string) => string> = {
  unreachable: W.outputs.notDeletedUnreachable,
  not_a_file: W.outputs.notAFile,
  failed: W.outputs.notDeleted,
}
function ask(output: Output) {
  asking.value = output.id
  delete failures[output.id]
  void nextTick(() => rows.get(output.id)?.toQuestion())
}
function cancel(output: Output) {
  asking.value = null
  delete failures[output.id]
  void nextTick(() => rows.get(output.id)?.toControl())
}
// Escape while a file is being deleted, wherever the focus is but in a
// dialog over the view, which takes it for its own.
useEventListener(
  document,
  'keydown',
  (event: KeyboardEvent) => {
    if (event.key === 'Escape' && deleting.value !== null && !(event.target instanceof Element && event.target.closest('dialog'))) event.preventDefault()
  },
  { capture: true },
)
async function confirm(output: Output) {
  if (deleting.value !== null) return
  const at = state.outputs.findIndex((each) => each.id === output.id)
  deleting.value = output.id
  delete failures[output.id]
  const ended = await props.list.remove(output)
  deleting.value = null
  if (ended !== 'deleted') {
    failures[output.id] = SAID[ended](output.name)
    void nextTick(() => rows.get(output.id)?.toQuestion())
    return
  }
  asking.value = null
  // The rows after it, then those before it, the nearest first.
  const near = [...state.outputs.slice(at), ...state.outputs.slice(0, at).reverse()]
  void nextTick(() => {
    if (!near.some((each) => rows.get(each.id)?.toRow())) (empty.value ?? title.value)?.focus()
  })
}
</script>

<template>
  <main ref="scroller" data-testid="files-view" class="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain" :aria-labelledby="TITLE_ID">
    <section
      data-testid="files"
      class="mx-auto w-full max-w-column min-w-0 pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-8 pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16"
    >
      <h1 :id="TITLE_ID" ref="title" data-testid="files-title" class="font-heading text-2xl font-semibold md:pointer-fine:text-3xl" tabindex="-1">{{ W.outputs.title }}</h1>
      <div data-testid="files-outcome" role="status">
        <p v-if="state.phase === 'reading'" data-testid="files-loading" class="mt-6 flex items-center gap-2 text-sm text-muted-foreground"><Spinner />{{ W.outputs.loading }}</p>
        <p v-else-if="shown && !state.outputs.length" ref="empty" data-testid="files-empty" class="mt-6 text-sm text-muted-foreground" tabindex="-1">{{ W.outputs.empty }}</p>
      </div>
      <Alert v-if="state.phase === 'failed'" data-testid="files-failed" variant="destructive" role="alert" class="mt-6">
        <CircleAlertIcon />
        <AlertDescription>{{ W.outputs.failed }}</AlertDescription>
        <AlertAction><Button variant="outline" type="button" @click="retry">{{ W.tryAgain }}</Button></AlertAction>
      </Alert>
      <template v-if="shown">
        <section v-for="day in days" :key="day.key" data-testid="files-day" class="mt-6">
          <h2 data-testid="files-day-title" class="mb-2 text-xs font-semibold">{{ day.label }}</h2>
          <Card>
            <ItemGroup as="ol" data-testid="files-list">
              <FileRow
                v-for="output in day.outputs"
                :key="output.id"
                :ref="(row) => hold(output, row)"
                :output="output"
                :asking="asking === output.id"
                :deleting="deleting === output.id"
                :held="deleting !== null"
                :failure="failures[output.id] ?? null"
                @view="(file) => emit('view', file)"
                @read="(file, link) => emit('read', file, link)"
                @ask="ask(output)"
                @cancel="cancel(output)"
                @confirm="confirm(output)"
              />
            </ItemGroup>
          </Card>
        </section>
        <div v-if="state.before !== null" data-testid="files-foot" class="mt-4 flex flex-col items-center gap-2">
          <FieldError v-if="state.olderFailed" data-testid="files-older-failed">{{ W.outputs.olderFailed }}</FieldError>
          <Button data-testid="files-older" variant="outline" type="button" :disabled="state.olderBusy" @click="props.list.older()">
            {{ state.olderBusy ? W.outputs.olderBusy : W.outputs.older }}
          </Button>
        </div>
      </template>
    </section>
  </main>
</template>
