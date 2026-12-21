<script setup lang="ts">
// FileTray: the files chosen for the next message (lib/tray.ts), in the
// box's card above the box to type in: a row of items that scrolls
// sideways when it holds more than the card is wide, and under it the
// tray's sentences, of what was refused and of why each item failed.
//
// An item is its picture's preview (FilePreview), a square, or its
// document's card (FileCard), with its remove control on its upper right
// corner. While it is prepared, the spinner stands in its lower left
// corner, or in its card's icon's place, and while it is uploaded, its
// progress; a failed item bears the failure's mark there, and one that an
// upload again can mend is a button that retries it, its mark the
// retry's. A screen reader hears each item's name and state, and each
// control by its name and the item's.
import { CircleAlertIcon, RotateCwIcon, XIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import { Progress } from '@/components/ui/progress'
import { Spinner } from '@/components/ui/spinner'
import { store } from '../app'
import type { Item } from '../lib/tray'
import { W } from '../lib/words'
import FileCard from './FileCard.vue'
import FilePreview from './FilePreview.vue'

const tray = store.tray
const sentences = computed(() => [...tray.state.sentences, ...tray.state.items.flatMap((item) => (item.failure ? [item.failure] : []))])

// What a screen reader hears of an item's state.
const STATE = { preparing: W.files.preparing, uploading: W.files.uploading, arrived: W.files.arrived, failed: W.files.failed }
const mended = (item: Item) => item.status === 'failed' && item.retry
// The disc an item's mark stands on over its picture.
const DISC = 'flex size-6 items-center justify-center rounded-full bg-card shadow-control'
</script>

<template>
  <div v-if="tray.state.items.length || sentences.length" data-testid="file-tray" class="flex min-w-0 flex-col gap-1 px-2 pt-2">
    <ul v-if="tray.state.items.length" role="list" :aria-label="W.files.tray" class="flex gap-2 overflow-x-auto overscroll-x-contain pt-1.5 pr-2 pb-1 pl-1">
      <li v-for="item in tray.state.items" :key="item.key" data-testid="tray-item" :data-state="item.status" class="relative flex shrink-0">
        <component
          :is="mended(item) ? 'button' : 'div'"
          data-testid="tray-face"
          :type="mended(item) ? 'button' : undefined"
          :aria-label="mended(item) ? W.files.retry(item.name) : undefined"
          class="relative flex rounded-well text-left"
          @click="mended(item) && tray.retry(item.key)"
        >
          <!-- A picture's name, which its preview cannot say, and every
               item's state. -->
          <span class="sr-only">{{ item.picture ? W.files.item(item.name, STATE[item.status]) : STATE[item.status] }}</span>
          <template v-if="item.picture">
            <span data-testid="tray-picture" class="block size-16 overflow-hidden rounded-well border border-border-subtle bg-sunken">
              <FilePreview v-if="item.source" :source="item.source" />
            </span>
            <span v-if="item.status !== 'arrived'" class="absolute bottom-1 left-1">
              <span :class="DISC">
                <Spinner v-if="item.status === 'preparing'" />
                <Progress v-else-if="item.status === 'uploading'" data-testid="tray-progress" :model-value="item.sent" :label="W.files.uploading" />
                <RotateCwIcon v-else-if="item.retry" data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
                <CircleAlertIcon v-else data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
              </span>
            </span>
          </template>
          <FileCard v-else :name="item.name" :type="item.type" :bytes="item.bytes" tone="tray" class="h-16 w-48 rounded-well py-2 pr-9">
            <template v-if="item.status !== 'arrived'" #mark>
              <Spinner v-if="item.status === 'preparing'" />
              <Progress v-else-if="item.status === 'uploading'" data-testid="tray-progress" :model-value="item.sent" :label="W.files.uploading" />
              <RotateCwIcon v-else-if="item.retry" data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
              <CircleAlertIcon v-else data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
            </template>
          </FileCard>
        </component>
        <Button
          data-testid="tray-remove"
          variant="outline"
          size="round"
          class="absolute -top-1.5 -right-1.5 text-muted-foreground before:inset-2.5"
          :aria-label="W.files.remove(item.name)"
          @click="tray.remove(item.key)"
        >
          <XIcon class="size-3.5" aria-hidden="true" />
        </Button>
      </li>
    </ul>
    <FieldError v-if="sentences.length" data-testid="tray-sentences" class="px-1" :errors="sentences" />
  </div>
</template>
