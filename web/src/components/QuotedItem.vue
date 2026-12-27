<script setup lang="ts">
// QuotedItem: one thing that the message quotes, in the message box, over the
// answer it is given: its words behind a rule, on two lines at the most, where a
// press shows them whole if they are more; the file it is about; and the control
// that takes it out. What is quoted is plain text, isolated, so that no mark in
// it turns the words round it. The part says what is asked of it, and changes
// nothing by itself: what is quoted is held by the store (lib/quoted.ts).
//
// One that asks has a field of its own under it (GrowField), which `answer`
// says each change of. While that is empty the agent's suggestion stands at its
// end, and a press on it says `accept`, by which it is put there as the user's
// own words, with the caret after them. One that asks nothing has no field, and
// the message's own stands under all that is quoted.
//
// Its file is a link to its bytes, drawn as its picture or a document's mark,
// and opens as a card's and a listed file's do, by lib/open.ts's pressed(): a
// picture in the viewer and Markdown or text in the reader, which the App holds
// (`view`, `read`), and any other where shared() sends it. `unopened` says at
// each press whether the bytes to share could not be read. One that is gone or
// cannot be opened is no link: its mark and its name stand there.
//
// The control that takes it out says so by `remove`, and whether by a key. The
// box gives the focus by toPlace(), to its answer with the caret where that was
// left, toEnd(), to its answer's end, toRemove() and toFile(). Where what is
// quoted scrolls, it is all in view while anything in it has the focus, as it
// grows too, or, where there is not the room, that is, with as much of the end
// of its words above it as there is room for (keepInView()). So that this is
// their last line at the least, the answer is never taller than leaves the room
// for it, in what the box says is seen at once (--quoted-room), but where a line
// of the answer leaves none.
import { FileTextIcon, XIcon } from '@lucide/vue'
import { unrefElement, useResizeObserver } from '@vueuse/core'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { Picture } from '@/components/ui/picture'
import type { AttachedFile } from '../lib/files'
import { pressed, readied } from '../lib/open'
import { fileFrom } from '../lib/outputs'
import type { Quoted } from '../lib/quoted'
import { FOCUS } from '../lib/tiles'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import GrowField from './GrowField.vue'

const props = defineProps<{ item: Quoted; agent: string }>()
const emit = defineEmits<{ answer: [words: string]; accept: []; remove: [byKey: boolean]; view: [file: AttachedFile]; read: [file: AttachedFile]; unopened: [is: boolean] }>()

const answer = computed({ get: () => props.item.answer, set: (words) => emit('answer', words) })
const field = useTemplateRef<InstanceType<typeof GrowField>>('field')
const toEnd = () => field.value?.toEnd()
function accept() {
  emit('accept')
  void nextTick(toEnd)
}

// Whether its words are more than two lines hold, by the lines themselves; and
// whether they are shown whole.
const said = useTemplateRef<HTMLElement>('said')
const isLong = ref(false)
const isWhole = ref(false)
function readLines() {
  const element = said.value
  if (element && !isWhole.value) isLong.value = element.scrollHeight > element.clientHeight
}
useResizeObserver(said, readLines)
watch(() => props.item.words, () => {
  isWhole.value = false
  void nextTick(readLines)
})

const file = computed(() => props.item.file && fileFrom(props.item.file))
function open(event: MouseEvent, opened: AttachedFile) {
  emit('unopened', false)
  void pressed(event, opened, { view: (each) => emit('view', each), read: (each) => emit('read', each) }).then((isRead) => {
    if (!isRead) emit('unopened', true)
  })
}

const root = useTemplateRef<HTMLElement>('root')
const link = useTemplateRef<HTMLElement>('link')
const remove = useTemplateRef<InstanceType<typeof Button>>('remove')
function keepInView() {
  const { activeElement: at } = document
  if (root.value?.contains(at)) for (const each of [root.value, said.value, at]) each?.scrollIntoView?.({ block: 'nearest' })
}
useResizeObserver(root, keepInView)
defineExpose({
  toPlace: () => field.value?.toPlace(),
  toEnd,
  toRemove: () => unrefElement(remove)?.focus(),
  toFile: () => link.value?.focus({ preventScroll: true }),
  keepInView,
})

// The answer's field, at its tallest: what is seen at once, less the last line of
// the question and what is between the two, which is a file's name too where the
// file is gone; and one line at the least.
const ANSWER = 'min-w-32 flex-1 [--field-most:max(--spacing(10),var(--quoted-room,100dvh)-var(--over))]'
const OVER = { words: '[--over:--spacing(7)]', name: '[--over:--spacing(13)]' }

// A small picture, or a document's mark on the card's own sunken fill; and
// what is suggested, a pill of one line or of two, and with the corners of
// that where it has more.
const FACE = 'size-9 rounded-sm bg-sunken text-foreground'
const SUGGESTED =
  'mr-1 mb-1 ml-auto h-auto max-w-[calc(100%-var(--spacing)*3)] shrink rounded-panel border-4 border-transparent bg-primary-subtle py-1 pr-3.5 pl-1 text-left text-sm whitespace-normal text-primary-text hover:bg-niche-bottom hover:text-primary-text dark:inset-ring dark:inset-ring-primary-edge'
</script>

<template>
  <div ref="root" data-testid="quoted" role="group" :aria-label="item.words" class="flex min-w-0 flex-col" @focusin="keepInView">
    <div class="flex items-start pt-1.5 pr-1 pl-4">
      <div class="my-2.5 mr-1 flex min-w-0 flex-1 flex-col gap-1.5">
        <blockquote class="flex border-l-3 border-primary-text pl-2.5 text-sm font-medium">
          <component
            :is="isLong ? 'button' : 'span'"
            data-testid="quoted-words"
            :type="isLong ? 'button' : undefined"
            :aria-expanded="isLong ? isWhole : undefined"
            :class="['min-w-0 text-left', isLong && ['-my-0.5 min-h-target rounded-xs', FOCUS]]"
            @click="isLong && (isWhole = !isWhole)"
          >
            <bdi ref="said" :class="['wrap-anywhere', isWhole ? 'block' : 'line-clamp-2']">{{ item.words }}</bdi>
          </component>
        </blockquote>
        <p v-if="item.file && !file" data-testid="quoted-file-named" class="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Picture v-if="item.file.picture" :src="item.file.picture" :of="item.file" marks-lost class="size-6 shrink-0 rounded-xs" />
          <FileTextIcon v-else class="size-icon-sm shrink-0" aria-hidden="true" />
          <bdi class="truncate">{{ item.file.name }}</bdi>
        </p>
      </div>
      <a
        v-if="file"
        ref="link"
        data-testid="quoted-file"
        :href="file.address"
        target="_blank"
        rel="noopener noreferrer"
        :aria-label="W.dashboard.openFile(file.name)"
        :title="file.name"
        :class="['grid size-target shrink-0 place-items-center rounded-well active:opacity-70', FOCUS]"
        @pointerdown="readied(file)"
        @click="(event) => open(event, file!)"
      >
        <Picture v-if="item.file!.picture" :src="item.file!.picture" :of="item.file" marks-lost :class="FACE" />
        <span v-else :class="['grid place-items-center', FACE]"><FileTextIcon class="size-icon" aria-hidden="true" /></span>
      </a>
      <Button ref="remove" data-testid="quoted-remove" variant="ghost" type="button" class="size-target shrink-0 p-0" :aria-label="W.dashboard.unquote(item.words)" @click="(event: MouseEvent) => emit('remove', event.detail === 0)">
        <XIcon aria-hidden="true" />
      </Button>
    </div>
    <div v-if="item.asks" :class="['flex flex-wrap items-center', file ? '-mt-1.5' : '-mt-2.5']">
      <GrowField ref="field" v-model="answer" data-testid="quoted-answer" :class="[ANSWER, item.file && !file ? OVER.name : OVER.words]" :aria-label="item.words" :placeholder="W.dashboard.yourAnswer" />
      <Button
        v-if="!item.answer && item.asks.suggestion"
        data-testid="quoted-suggestion"
        variant="ghost"
        type="button"
        :class="SUGGESTED"
        @click="accept"
      >
        <AgentPortrait :name="agent" size="request" /><span class="min-w-0 wrap-anywhere"><span class="sr-only">{{ W.dashboard.suggests(agent) }}</span> <bdi>{{ item.asks.suggestion }}</bdi></span>
      </Button>
    </div>
  </div>
</template>
