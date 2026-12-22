<script setup lang="ts">
// ReaderView: the reader, a view of the frame of its own, where a Markdown
// or text file of the conversation is drawn whole, in the column the log
// is drawn in: its name and its facts, then the file. The App holds the
// reader (lib/reader.ts), which reads the file's bytes once; the frame's
// top holds the way back and the share control.
//
// Markdown is drawn by the renderer the replies use (lib/markdown.ts,
// documentHtml()), in the typography of a reply's tile set for a page:
// A's colours (prose-tile), its headings in A's weight and the theme's
// sizes, and its code in wells of the muted fill, which reads on the
// page's ground in both themes, where a reply's sunken one reads on his
// tile. A link to a heading of the document brings that heading to the
// top's lower edge, where the scroller's padding stands, and gives it the
// focus, with no change to the page's address. Any other text is drawn as
// its text, wrapped, in the theme's face for code, and never as Markdown.
//
// While its bytes arrive it says so beside the spinner. When they could not
// be read it says so, with a way to read them again; when the server has
// no record of the file, or no longer its bytes, it says which; and when
// they are more than the reader draws, it says so and offers the share
// control in their place, and draws nothing.
//
// The view opens with the focus on the file's name, so that keyboard and
// screen reader users start where the screen does, and a retry gives it
// back there.
import { CircleAlertIcon, InfoIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { ShareControl } from '@/components/ui/share'
import { Spinner } from '@/components/ui/spinner'
import { filePath } from '../lib/files'
import { documentHtml } from '../lib/markdown'
import { shared, sharingOf } from '../lib/open'
import { isMarkdown, type Reader } from '../lib/reader'
import { W } from '../lib/words'

const props = defineProps<{ reader: Reader }>()

const TITLE_ID = 'reader-title'

// A reply's typography, set for a page: the prose's own rhythm, A's colours
// and weights, the theme's sizes, and code in muted wells, its code a block
// in its well, so that its first line stands where the others do.
const PROSE =
  'prose prose-tile max-w-none text-base prose-headings:font-semibold prose-h1:text-2xl prose-h2:text-xl prose-h3:text-lg prose-h4:text-base prose-a:font-normal prose-pre:rounded-well prose-pre:bg-muted prose-pre:*:block prose-code:rounded-xs prose-code:bg-muted prose-code:px-1 prose-code:font-normal prose-code:before:content-none prose-code:after:content-none'

const file = computed(() => props.reader.state.file)
const reading = computed(() => props.reader.reading.value)
const html = computed(() => (reading.value.state === 'drawn' && file.value && isMarkdown(file.value) ? documentHtml(reading.value.text) : null))
const text = computed(() => (reading.value.state === 'drawn' && html.value === null ? reading.value.text : null))
const sharing = computed(() => (file.value ? sharingOf(file.value) : 'tab'))

const title = ref<HTMLElement | null>(null)
const article = ref<HTMLElement | null>(null)
const toTitle = () => void nextTick(() => title.value?.focus({ preventScroll: true }))
onMounted(toTitle)

function retry() {
  props.reader.retry()
  toTitle()
}

// The share control in place of a document too large to draw.
function share(event: MouseEvent) {
  const given = reading.value
  if (file.value) void shared(event, file.value, { bytes: given.state === 'large' ? given.bytes : undefined })
}

// A link to a heading of the document: the heading is brought to the top's
// lower edge and given the focus.
function follow(event: MouseEvent) {
  const link = event.target instanceof Element ? event.target.closest('a[href^="#"]') : null
  if (!link || !article.value?.contains(link)) return
  event.preventDefault()
  const heading = document.getElementById(link.getAttribute('href')!.slice(1))
  if (!heading || !article.value.contains(heading)) return
  heading.scrollIntoView({ block: 'start' })
  heading.focus({ preventScroll: true })
}
</script>

<template>
  <main data-testid="reader-view" class="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain" :aria-labelledby="TITLE_ID">
    <article
      v-if="file"
      ref="article"
      data-testid="reader"
      class="mx-auto w-full max-w-column min-w-0 pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-8 pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16"
      @click="follow"
    >
      <header data-testid="reader-head" class="mb-6 flex flex-col gap-1">
        <h1 :id="TITLE_ID" ref="title" data-testid="reader-title" class="font-heading text-base font-semibold wrap-anywhere" tabindex="-1"><bdi>{{ file.name }}</bdi></h1>
        <p data-testid="reader-facts" class="text-sm text-muted-foreground tabular-nums">{{ W.files.facts(W.files.type(file.media_type), W.files.size(file.bytes)) }}</p>
      </header>
      <p v-if="reading.state === 'reading'" data-testid="reader-loading" role="status" class="flex items-center gap-2 text-sm text-muted-foreground">
        <Spinner />{{ W.reader.loading }}
      </p>
      <Alert v-else-if="reading.state === 'failed'" data-testid="reader-failed" variant="destructive" role="alert">
        <CircleAlertIcon />
        <AlertDescription class="wrap-anywhere">{{ W.files.notOpened(file.name) }}</AlertDescription>
        <AlertAction><Button variant="outline" type="button" @click="retry">{{ W.tryAgain }}</Button></AlertAction>
      </Alert>
      <Alert v-else-if="reading.state === 'missing' || reading.state === 'gone'" data-testid="reader-gone" variant="warning" role="status">
        <TriangleAlertIcon />
        <AlertDescription class="wrap-anywhere">{{ reading.state === 'missing' ? W.reader.missing(file.name) : W.reader.gone(file.name) }}</AlertDescription>
      </Alert>
      <Alert v-else-if="reading.state === 'large'" data-testid="reader-large" role="note">
        <InfoIcon />
        <AlertDescription class="wrap-anywhere">{{ W.reader.tooLarge(file.name, sharing) }}</AlertDescription>
        <AlertAction>
          <ShareControl data-testid="reader-large-share" size="default" :href="filePath(file.id)" :opens="sharing" @click="share">
            {{ sharing === 'share' ? W.files.shareWords : W.files.openInTabWords }}
          </ShareControl>
        </AlertAction>
      </Alert>
      <div v-else-if="html !== null" data-testid="reader-document" :class="PROSE" v-html="html"></div>
      <pre v-else data-testid="reader-text" class="font-mono text-sm whitespace-pre-wrap wrap-anywhere">{{ text }}</pre>
    </article>
  </main>
</template>
