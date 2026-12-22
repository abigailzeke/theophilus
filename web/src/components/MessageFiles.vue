<script setup lang="ts">
// MessageFiles: a message's files, in its bubble, in either direction.
// Its pictures are one tile: a picture alone at its own proportions, never
// cropped, as large as fits 256 wide and 320 tall; several as a grid of
// squares two to a row, the first across its row when they are odd in
// number, the grid's outer corners the tile's. Each document follows as a
// card (FileCard) in its sender's tone, quiet in an earlier session, her
// pale green or his pale grey (lib/tiles.ts). A picture is a button that
// opens it in the viewer, named by its file's name; a document a link to
// its bytes, which opens as lib/open.ts says: Markdown and text in the
// reader, which App.vue holds (`read`), and any other where shared()
// sends it, saying so in a sentence under it when its bytes could not be
// read to share it. A press with a key held, or by another button, is the
// link's own, which opens a new tab. A card carries its file's ID as a
// handle of the App's own, data-card, by which the way back from the
// reader finds it again. Each picture's button takes the kit's focus ring.
//
// Each picture and card has its width and height before it loads, from
// what the server says of it, so that nothing moves as it arrives. Her
// files draw the ring her message draws round what it shows while its
// control has the keyboard's focus (`ring`); his are inside his
// message's own.
import { computed, ref } from 'vue'
import { FieldError } from '@/components/ui/field'
import { filePath, isPicture, type AttachedFile } from '../lib/files'
import { openingOf, shared, warm } from '../lib/open'
import { aloneSize, FOCUS, gridCorners, RING, toneOf, type Side } from '../lib/tiles'
import { W } from '../lib/words'
import FileCard from './FileCard.vue'

const props = defineProps<{ files: AttachedFile[]; side: Side; quiet?: boolean; ring?: boolean }>()
const emit = defineEmits<{ view: [file: AttachedFile]; read: [file: AttachedFile, card: HTMLElement] }>()

const pictures = computed(() => props.files.filter(isPicture))
const documents = computed(() => props.files.filter((file) => !isPicture(file)))
const tone = computed(() => toneOf(props.side, props.quiet))
const alone = computed(() => (pictures.value.length === 1 ? aloneSize(pictures.value[0].width, pictures.value[0].height) : null))

// A picture's tile: alone, its corners the tile's; in a grid, a square,
// or across its row for the first of an odd number, with the tile's corner
// at each of the grid's outer corners it stands at.
function tileOf(index: number): string {
  if (alone.value) return 'rounded-tile'
  const across = index === 0 && pictures.value.length % 2 === 1
  return `${across ? 'col-span-2 aspect-[2/1]' : 'aspect-square'} ${gridCorners(pictures.value.length, index)}`
}

// The document whose bytes could not be read to share it.
const unopened = ref<string | null>(null)
function opening(file: AttachedFile) {
  if (openingOf(file) === 'share') void warm(file)
}
function open(event: MouseEvent, file: AttachedFile) {
  if (openingOf(file) === 'reader') {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    emit('read', file, event.currentTarget as HTMLElement)
    return
  }
  unopened.value = null
  void shared(event, file).then((read) => {
    if (!read) unopened.value = file.id
  })
}
</script>

<template>
  <div data-testid="message-files" :class="['flex max-w-full min-w-0 flex-col gap-1', props.side === 'user' ? 'items-end' : 'items-start']">
    <div v-if="pictures.length" data-testid="file-pictures" :class="['max-w-full rounded-tile', !alone && 'grid w-64 grid-cols-2 gap-1', props.ring && RING]">
      <button
        v-for="(file, index) in pictures"
        :key="file.id"
        data-testid="file-picture"
        type="button"
        :class="['block min-w-0 max-w-full overflow-hidden bg-muted', FOCUS, tileOf(index)]"
        :aria-label="W.files.view(file.name)"
        @click="emit('view', file)"
      >
        <img
          :src="filePath(file.id)"
          :width="alone?.width ?? file.width ?? undefined"
          :height="alone?.height ?? file.height ?? undefined"
          alt=""
          decoding="async"
          :class="alone ? 'block h-auto max-w-full' : 'block size-full object-cover'"
        />
      </button>
    </div>
    <template v-for="file in documents" :key="file.id">
      <a
        data-testid="file-document"
        :data-card="file.id"
        :href="filePath(file.id)"
        target="_blank"
        rel="noopener noreferrer"
        :class="['flex w-64 max-w-full rounded-tile', props.ring && RING]"
        @pointerdown="opening(file)"
        @click="open($event, file)"
      >
        <FileCard :name="file.name" :type="file.media_type" :bytes="file.bytes" :tone="tone" class="w-full" />
      </a>
      <FieldError v-if="unopened === file.id" data-testid="file-unopened" class="max-w-64 wrap-anywhere">{{ W.files.notOpened(file.name) }}</FieldError>
    </template>
  </div>
</template>
