<script setup lang="ts">
// MessageFiles: a message's files, in its bubble, in either direction.
// Its pictures are one tile: a picture alone at its own proportions, up to
// a tile's height, and several as a grid of squares two to a row, the
// first across the row when they are odd in number. Each document follows
// as a card (FileCard) in the sender's tone. A picture is a button that
// opens it in the viewer, named by its file's name; a document a link to
// its bytes, which opens as lib/open.ts says, and says so in a sentence
// under it when its bytes could not be read to share it.
//
// Each picture and card has its width and height before it loads, from
// what the server says of it, so that nothing moves as it arrives. Her
// files draw the ring her message draws round what it shows while its
// control has the keyboard's focus (`ring`); his are inside his
// message's own.
import { computed, ref } from 'vue'
import { FieldError } from '@/components/ui/field'
import { filePath, isPicture, type AttachedFile } from '../lib/files'
import { openingOf, share, warm } from '../lib/open'
import { W } from '../lib/words'
import FileCard from './FileCard.vue'

const props = defineProps<{ files: AttachedFile[]; side: 'user' | 'agent'; quiet?: boolean; ring?: boolean }>()
const emit = defineEmits<{ view: [file: AttachedFile] }>()

const RING = 'message-focus:outline-3 message-focus:outline-offset-2 message-focus:outline-ring'
const pictures = computed(() => props.files.filter(isPicture))
const documents = computed(() => props.files.filter((file) => !isPicture(file)))
const tone = computed(() => (props.quiet ? 'quiet' : props.side))

// A picture's tile: alone, as tall as its proportions make it, up to a
// tile's height, or a square of the grid, the first across its row when
// the pictures are odd in number.
function tileOf(file: AttachedFile, index: number): string {
  if (pictures.value.length === 1) return file.width && file.height ? 'rounded-tile' : 'aspect-square rounded-tile'
  return index === 0 && pictures.value.length % 2 ? 'col-span-2 aspect-[2/1] rounded-well' : 'aspect-square rounded-well'
}

// The document whose bytes could not be read to share it.
const unopened = ref<string | null>(null)
function opening(file: AttachedFile) {
  if (openingOf(file) === 'share') void warm(file)
}
function open(event: MouseEvent, file: AttachedFile) {
  if (openingOf(file) !== 'share') return
  event.preventDefault()
  unopened.value = null
  void share(file).then((read) => {
    if (!read) unopened.value = file.id
  })
}
</script>

<template>
  <div data-testid="message-files" :class="['flex max-w-full min-w-0 flex-col gap-1', props.side === 'user' ? 'items-end' : 'items-start']">
    <div v-if="pictures.length" data-testid="file-pictures" :class="['grid w-64 max-w-full', pictures.length > 1 && 'grid-cols-2 gap-1', props.ring && RING, pictures.length > 1 ? 'rounded-well' : 'rounded-tile']">
      <button
        v-for="(file, index) in pictures"
        :key="file.id"
        data-testid="file-picture"
        type="button"
        :class="['block min-w-0 overflow-hidden bg-muted', tileOf(file, index)]"
        :aria-label="W.files.view(file.name)"
        @click="emit('view', file)"
      >
        <img
          :src="filePath(file.id)"
          :width="file.width ?? undefined"
          :height="file.height ?? undefined"
          alt=""
          decoding="async"
          :class="pictures.length === 1 && file.width && file.height ? 'block h-auto max-h-80 w-full object-cover' : 'block size-full object-cover'"
        />
      </button>
    </div>
    <template v-for="file in documents" :key="file.id">
      <a
        data-testid="file-document"
        :href="filePath(file.id)"
        target="_blank"
        rel="noopener noreferrer"
        :class="['flex w-64 max-w-full rounded-tile', props.ring && RING]"
        @pointerdown="opening(file)"
        @click="open($event, file)"
      >
        <FileCard :name="file.name" :type="file.media_type" :bytes="file.bytes" :tone="tone" class="w-full" />
      </a>
      <FieldError v-if="unopened === file.id" data-testid="file-unopened">{{ W.files.notOpened(file.name) }}</FieldError>
    </template>
  </div>
</template>
