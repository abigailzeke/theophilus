<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockQuestion, OpenPart } from '.'
import { CheckIcon, ClockIcon, FileTextIcon, ReplyIcon } from '@lucide/vue'
import { inject, reactive, useId, watch } from 'vue'
import { Item } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'
import { firstLines, OPEN_PART, UNDER } from '.'
import BlockRows from './BlockRows.vue'

// Questions, each a row the card's width, split by hairlines and known by
// its number: the question, whole however long it is; what it asks for,
// which a screen reader hears in words; under it whose suggestion follows,
// that suggestion in the text's colour, and why; or, with a reason and no
// suggestion, whose that is, and the reason; and the file it is about, its
// name on one line beside its picture, or a file's icon.
//
// - One that is given `reply`, the words it is heard by as a control, can be
//   pressed: its row then has one control, whose box is the whole of it, over
//   whatever covers the card, so that all of a question is pressed, ringed
//   and brought into view as one; and a circle with a reply's arrow stands at
//   the row's end. A press is said by `reply`, with the question's number.
//   Without those words a question is there to be read.
// - Where the place it stands in covers some of it, as that tells by
//   OPEN_PART, such a question takes a press, on the whole of its row, while
//   some of its words can be read, and none while none can: the pointer then
//   finds nothing there to press. A key it takes wherever it stands.
// - One that is quoted has that circle whole and ticked; and one that is
//   answered is in grey, with no circle and no control. `stands`, the line
//   that says so, takes the place of all that is under the question.
// - `short` is for a place that shows a few at a glance, in rows of one
//   height: the question in as many lines as its row has room for, and under
//   it one line alone, of what is suggested or of the file it is about. Whose
//   the suggestion is, is heard and not drawn where the row is very narrow
//   for its text, so that the suggestion itself has the line.
// - A long block may be shown in part, by `most` and `rest` (BlockRows.vue).
const props = defineProps<{
  items: readonly BlockQuestion[]
  most?: number
  rest?: string
  short?: boolean
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ reply: [number: number], more: [] }>()
// Two blocks on one page may hold questions of the same number.
const id = useId()
const linesOf = ({ stands, suggestion, file }: BlockQuestion) => firstLines(Boolean(stands || suggestion || file))
const canReply = ({ reply, state }: BlockQuestion) => Boolean(reply) && state !== 'answered'

// The rows, and the questions of which no word can be read, by their numbers,
// where the place they stand in tells what of it is in the open.
const rows = new Map<number, Element>()
const unread = reactive(new Set<number>())
const openPart = inject(OPEN_PART, null)
if (openPart) {
  watch(openPart, (open) => {
    for (const [number, row] of rows) {
      if (!open || linesDrawn(row).some((line) => isRead(line, open))) unread.delete(number)
      else unread.add(number)
    }
  }, { flush: 'post' })
}

// Each line of the words drawn in a row, by its box in the window.
function linesDrawn(row: Element) {
  const words = document.createTreeWalker(row, NodeFilter.SHOW_TEXT, ({ parentElement }) => (parentElement!.closest('.sr-only') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT))
  const range = document.createRange()
  const lines: DOMRect[] = []
  while (words.nextNode()) {
    range.selectNode(words.currentNode)
    lines.push(...range.getClientRects())
  }
  return lines
}

// Whether a line can be read: whether a third of its letters' height, at the
// least, is in the open. They stand in a line's box from the top of its
// capitals to just over the foot of them, in shares of its height.
const LETTERS = [0.22, 0.76] as const
function isRead({ top, height }: DOMRect, open: OpenPart) {
  const [from, to] = LETTERS.map((share) => top + height * share)
  return Math.min(to, open.bottom) - Math.max(from, open.top) >= (to - from) / 3
}
</script>

<template>
  <BlockRows
    v-slot="{ item }"
    as="ol"
    data-slot="block-questions"
    :items="items"
    :key-of="({ number }) => number"
    :most="most"
    :rest="rest"
    :short="short"
    :class="props.class"
    @more="emit('more')"
  >
    <Item data-slot="block-question" :data-state="item.state ?? 'asked'" class="relative py-0">
      <div :ref="(row) => (row ? rows.set(item.number, row as Element) : rows.delete(item.number))" class="grid flex-1 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 self-stretch" :class="!short && 'py-3.5'">
        <div class="min-w-0">
          <!-- A question that is a control has the whole row for its box,
               and its ::after draws the shade and the ring. It is named by
               the question, whose words as they are drawn are then for the
               eye alone. -->
          <h3 class="flex text-control wrap-anywhere" :class="item.state === 'answered' ? 'font-medium text-muted-foreground' : 'font-heading font-semibold'">
            <button
              v-if="canReply(item)"
              type="button"
              :aria-label="item.reply ?? undefined"
              :aria-describedby="`${id}-${item.number}`"
              class="absolute top-0 -left-2.5 z-2 h-full w-[calc(100%+var(--spacing)*5)] after:absolute after:inset-x-0 after:inset-y-0.5 after:rounded-xl after:transition-colors hover:after:bg-accent focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-ring active:after:bg-pressed motion-reduce:after:transition-none"
              :class="unread.has(item.number) && 'pointer-events-none'"
              @click="emit('reply', item.number)"
            />
            <bdi :aria-hidden="canReply(item) || undefined" :class="short && linesOf(item)">{{ item.question }}</bdi>
          </h3>
          <div :id="`${id}-${item.number}`" class="text-sm text-muted-foreground" :class="short && UNDER">
            <p v-if="item.stands" data-slot="block-stands" class="flex items-center gap-1.5" :class="[!short && 'mt-1', item.state === 'quoted' && 'font-medium text-primary-text']">
              <ClockIcon v-if="item.state === 'answered'" class="size-icon-sm shrink-0" aria-hidden="true" /><span :class="short && 'truncate'">{{ item.stands }}</span>
            </p>
            <template v-else>
              <span class="sr-only">{{ item.says }}</span>
              <p v-if="short && (item.suggestion || item.file)" data-slot="block-line" class="truncate">
                <template v-if="item.suggestion"><span class="@max-[14rem]:sr-only">{{ item.suggestion.by }}</span> <bdi class="text-foreground">{{ item.suggestion.words }}</bdi></template>
                <bdi v-else>{{ item.file }}</bdi>
              </p>
              <template v-else-if="!short">
                <p v-if="item.suggestion" data-slot="block-suggestion" class="mt-1 text-pretty wrap-anywhere">
                  {{ item.suggestion.by }} <bdi class="text-foreground">{{ item.suggestion.words }}</bdi>{{ item.suggestion.stop }} <bdi v-if="item.suggestion.why">{{ item.suggestion.why }}</bdi>
                </p>
                <p v-else-if="item.reason" data-slot="block-reason" class="mt-1 text-pretty wrap-anywhere">
                  {{ item.reason.by }} <bdi>{{ item.reason.words }}</bdi>
                </p>
                <p v-if="item.file || item.picture" data-slot="block-file" class="mt-2 flex items-center gap-2">
                  <Picture v-if="item.picture" :src="item.picture" :of="items" marks-lost class="size-10 shrink-0 rounded-sm" />
                  <FileTextIcon v-else class="size-icon-sm shrink-0" aria-hidden="true" />
                  <bdi v-if="item.file" class="truncate">{{ item.file }}</bdi>
                </p>
              </template>
            </template>
          </div>
        </div>
        <span
          v-if="canReply(item)"
          data-slot="block-reply"
          aria-hidden="true"
          class="grid size-face place-items-center rounded-full dark:inset-ring dark:inset-ring-primary-edge"
          :class="item.state === 'quoted' ? 'bg-primary text-primary-foreground' : 'bg-primary-subtle text-primary-text'"
        >
          <CheckIcon v-if="item.state === 'quoted'" class="size-5/9" />
          <ReplyIcon v-else class="size-5/9" />
        </span>
      </div>
    </Item>
  </BlockRows>
</template>
