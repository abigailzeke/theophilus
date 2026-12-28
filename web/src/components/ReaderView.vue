<script setup lang="ts">
// ReaderView: the reader, a view of the frame of its own, where a Markdown
// or text file of the conversation is drawn whole, in the column the log
// is drawn in: its name and its facts, then the file. The App holds the
// reader (lib/reader.ts), which reads the file's bytes once; the frame's
// top holds the way back and, where lib/reader.ts says, the share control
// (ReaderShare).
//
// Markdown is drawn as a document is, by DocumentText. Any other text is
// drawn as its text, wrapped, in the theme's face for code, and never as
// Markdown.
//
// While its bytes arrive it says so beside the spinner. When they could not
// be read it says so, with a way to read them again; when the server has
// no record of the file, or no longer its bytes, it says which; and when
// they are more than the reader draws of their kind, it says so and offers
// the share control in their place, its only one, and draws nothing. These
// outcomes stand in one container that stays, a status, so that each is
// said as it arrives; a failure is an alert of its own, standing after it.
//
// The view opens with the focus on the file's name, so that keyboard and
// screen reader users start where the screen does, and a retry gives it
// back there.
import { CircleAlertIcon, InfoIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { isMarkdown, type Reader } from '../lib/reader'
import { W } from '../lib/words'
import DocumentText from './DocumentText.vue'
import ReaderShare from './ReaderShare.vue'

const props = defineProps<{ reader: Reader }>()

const TITLE_ID = 'reader-title'

const file = computed(() => props.reader.state.file)
const reading = computed(() => props.reader.reading.value)
const text = computed(() => (reading.value.state === 'drawn' ? reading.value.text : null))
const sharing = computed(() => props.reader.state.sharing)

const title = ref<HTMLElement | null>(null)
const toTitle = () => void nextTick(() => title.value?.focus({ preventScroll: true }))
onMounted(toTitle)

function retry() {
  props.reader.retry()
  toTitle()
}
</script>

<template>
  <main data-testid="reader-view" class="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain" :aria-labelledby="TITLE_ID">
    <article
      v-if="file"
      data-testid="reader"
      class="mx-auto w-full max-w-column min-w-0 pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-[calc(env(safe-area-inset-bottom)+--spacing(8))] pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16"
    >
      <header data-testid="reader-head" class="mb-6 flex flex-col gap-1">
        <h1 :id="TITLE_ID" ref="title" data-testid="reader-title" class="font-heading text-base font-semibold wrap-anywhere" tabindex="-1"><bdi>{{ file.name }}</bdi></h1>
        <p data-testid="reader-facts" class="text-sm text-muted-foreground tabular-nums">{{ W.files.facts(W.files.type(file.media_type), W.files.size(file.bytes)) }}</p>
      </header>
      <div data-testid="reader-outcome" role="status">
        <p v-if="reading.state === 'reading'" data-testid="reader-loading" class="flex items-center gap-2 text-sm text-muted-foreground">
          <Spinner />{{ W.reader.loading }}
        </p>
        <Alert v-else-if="reading.state === 'missing' || reading.state === 'gone'" data-testid="reader-gone" variant="warning" role="note">
          <TriangleAlertIcon />
          <AlertDescription class="wrap-anywhere">{{ reading.state === 'missing' ? W.reader.missing(file.name) : W.reader.gone(file.name) }}</AlertDescription>
        </Alert>
        <Alert v-else-if="reading.state === 'large'" data-testid="reader-large" role="note">
          <InfoIcon />
          <AlertDescription class="wrap-anywhere">{{ W.reader.tooLarge(file.name, sharing) }}</AlertDescription>
          <AlertAction><ReaderShare data-testid="reader-large-share" :reader="props.reader" size="default" /></AlertAction>
        </Alert>
      </div>
      <Alert v-if="reading.state === 'failed'" data-testid="reader-failed" variant="destructive" role="alert">
        <CircleAlertIcon />
        <AlertDescription class="wrap-anywhere">{{ W.files.notOpened(file.name) }}</AlertDescription>
        <AlertAction><Button variant="outline" type="button" @click="retry">{{ W.tryAgain }}</Button></AlertAction>
      </Alert>
      <DocumentText v-if="text !== null && isMarkdown(file)" data-testid="reader-document" :text="text" />
      <pre v-else-if="text !== null" data-testid="reader-text" class="font-mono text-sm whitespace-pre-wrap wrap-anywhere">{{ text }}</pre>
    </article>
  </main>
</template>
