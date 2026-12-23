<script setup lang="ts">
// FileRow: one file of the Files view as one row of its list: its mark,
// its name, the folder it lies in under outputs/, where it lies in one,
// and its type, its size and the time it was last changed, in the forms a
// file's card and the log use; and, at the row's end, the control that
// deletes it.
//
// A file that opens is a link to its bytes, the kit's ItemLink from the
// row's start to its control, and opens as a card does, by lib/open.ts's
// pressed(): a picture in the viewer and Markdown or text in the reader,
// which the App holds (`view`, `read`), any other where shared() sends it,
// saying so under the row when its bytes could not be read to share it;
// and a press with a key held, or by another button, is the link's own,
// which opens a new tab. A file the server would not serve is no link: it
// says why it cannot be opened, and offers nothing that would fail. The
// link carries the file's ID as a handle of the App's own, data-output, by
// which the way back from a file opened finds it again.
//
// The delete control, which a file that cannot be deleted has none of,
// stands apart from the link, a round control of its own, named by its
// file, and asks before it deletes, in the manner
// Settings asks before it removes a connection: the question on a line of
// its own under the row, on the sunken fill, naming the file and what
// deleting means, and put away by Cancel, or Escape, or the control again.
// The deleting is the view's (`confirm`). While it runs (`deleting`) the
// question's answers are held, and while any file's does (`held`) the
// control is, each by aria-disabled, so that it keeps the focus it has; and
// where it failed (`failure`) the question says why, and its Delete reads
// Retry.
//
// The elements' ids are the row's own. The view gives the focus, by what
// the row exposes: toRow(), to its link, or its control where it has none,
// saying whether it had either;
// toQuestion(), to the question's Delete, the whole question brought into
// view; and toControl(), to the control.
import { FileIcon, FileTextIcon, ImageIcon, Trash2Icon } from '@lucide/vue'
import { computed, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { CardDescription } from '@/components/ui/card'
import { FieldError } from '@/components/ui/field'
import { Item, ItemActions, ItemContent, ItemDescription, ItemLink, ItemTitle } from '@/components/ui/item'
import { isPicture, type AttachedFile } from '../lib/files'
import { pressed, readied } from '../lib/open'
import type { Output } from '../lib/outputs'
import { clockTime } from '../lib/when'
import { W } from '../lib/words'

const props = defineProps<{ output: Output; asking: boolean; deleting: boolean; held: boolean; failure: string | null }>()
const emit = defineEmits<{
  view: [file: AttachedFile, link: HTMLElement]
  read: [file: AttachedFile, link: HTMLElement]
  ask: []
  cancel: []
  confirm: []
}>()

const ids = computed(() => {
  const base = `file-${props.output.id}`
  return { link: `${base}-link`, remove: `${base}-delete`, ask: `${base}-ask`, words: `${base}-ask-words`, confirm: `${base}-confirm` }
})
const file = computed(() => props.output.file)
const mark = computed(() => (file.value === null ? FileIcon : isPicture(file.value) ? ImageIcon : FileTextIcon))
const facts = computed(() => W.outputs.facts(W.files.type(file.value?.media_type ?? ''), W.files.size(props.output.bytes), clockTime(props.output.changed, undefined, false)))
const refusal = computed(() => {
  const kind = props.output.refused
  if (kind === null) return null
  return Object.hasOwn(W.outputs.refused, kind) ? W.outputs.refused[kind] : W.outputs.refusedOther
})

// Whether its bytes could not be read to share it, at its last press.
const unopened = ref(false)
function open(event: MouseEvent) {
  const opened = file.value
  if (!opened) return
  const link = event.currentTarget as HTMLElement
  unopened.value = false
  void pressed(event, opened, { view: (each) => emit('view', each, link), read: (each) => emit('read', each, link) }).then((read) => {
    if (!read) unopened.value = true
  })
}

function cancel() {
  if (!props.deleting) emit('cancel')
}

const element = (id: string) => document.getElementById(id)
defineExpose({
  toRow: (): boolean => {
    const taker = element(ids.value.link) ?? element(ids.value.remove)
    taker?.focus()
    return taker !== null
  },
  toQuestion: () => {
    element(ids.value.confirm)?.focus({ preventScroll: true })
    element(ids.value.ask)?.scrollIntoView?.({ block: 'nearest' })
  },
  toControl: () => element(ids.value.remove)?.focus({ preventScroll: true }),
})
</script>

<template>
  <Item data-testid="file-row" align="center" class="gap-x-1 gap-y-0 py-0 pr-2">
    <ItemLink
      v-if="file"
      :id="ids.link"
      data-testid="file-link"
      :data-output="output.id"
      :href="file.address"
      target="_blank"
      rel="noopener noreferrer"
      class="py-3 pr-2 pl-4"
      @pointerdown="readied(file)"
      @click="open"
    >
      <component :is="mark" class="size-icon shrink-0 text-muted-foreground" aria-hidden="true" />
      <ItemContent>
        <ItemTitle data-testid="file-row-name"><bdi>{{ output.name }}</bdi></ItemTitle>
        <ItemDescription v-if="output.folder" data-testid="file-row-folder">{{ W.outputs.folder(output.folder) }}</ItemDescription>
        <ItemDescription data-testid="file-row-facts" class="tabular-nums">{{ facts }}</ItemDescription>
      </ItemContent>
    </ItemLink>
    <div v-else data-testid="file-unopenable" class="flex min-h-target min-w-0 flex-1 items-center gap-3 py-3 pr-2 pl-4">
      <component :is="mark" class="size-icon shrink-0 text-muted-foreground" aria-hidden="true" />
      <ItemContent>
        <ItemTitle data-testid="file-row-name"><bdi>{{ output.name }}</bdi></ItemTitle>
        <ItemDescription v-if="output.folder" data-testid="file-row-folder">{{ W.outputs.folder(output.folder) }}</ItemDescription>
        <ItemDescription data-testid="file-row-facts" class="tabular-nums">{{ facts }}</ItemDescription>
        <ItemDescription data-testid="file-row-refused">{{ refusal }}</ItemDescription>
      </ItemContent>
    </div>
    <ItemActions v-if="output.deletable">
      <Button
        :id="ids.remove"
        data-testid="file-delete"
        variant="outline"
        size="round"
        type="button"
        :aria-label="W.outputs.delete(output.name)"
        :aria-expanded="asking ? 'true' : 'false'"
        :aria-controls="asking ? ids.ask : undefined"
        :aria-disabled="held ? 'true' : undefined"
        @click="asking ? cancel() : emit('ask')"
      >
        <Trash2Icon aria-hidden="true" />
      </Button>
    </ItemActions>
    <FieldError v-if="unopened" data-testid="file-unopened" class="basis-full px-4 pb-3 wrap-anywhere">{{ W.files.notOpened(output.name) }}</FieldError>
    <!-- The question before a deletion, on a line of its own under the
         row, on the sunken fill, as Settings asks before it removes a
         connection. -->
    <div
      v-if="asking"
      :id="ids.ask"
      data-testid="file-ask"
      class="mb-3 ml-2 flex basis-full flex-col gap-2 rounded-md border border-border-subtle bg-sunken p-3"
      role="group"
      :aria-labelledby="ids.words"
      @keydown.esc.prevent="cancel"
    >
      <p :id="ids.words" data-testid="file-ask-words" class="font-semibold wrap-anywhere">{{ W.outputs.deleteAsk(output.name) }}</p>
      <CardDescription as="p" data-testid="file-ask-says">{{ W.outputs.deleteSays }}</CardDescription>
      <FieldError v-if="failure" data-testid="file-not-deleted" class="wrap-anywhere">{{ failure }}</FieldError>
      <div class="flex flex-wrap gap-2">
        <Button :id="ids.confirm" data-testid="file-confirm" type="button" :aria-disabled="deleting ? 'true' : undefined" @click="emit('confirm')">
          {{ deleting ? W.outputs.deleting : failure ? W.tryAgain : W.outputs.deleteYes }}
        </Button>
        <Button data-testid="file-cancel" variant="outline" type="button" :aria-disabled="deleting ? 'true' : undefined" @click="cancel">{{ W.outputs.cancel }}</Button>
      </div>
    </div>
  </Item>
</template>
