<script setup lang="ts">
// FileTray: the files chosen for the next message (lib/tray.ts), in the
// box's card above the box to type in: a row of items that scrolls
// sideways when it holds more than the card is wide, and under it the
// tray's sentences, of what was refused and of why each item failed, each
// wrapping inside the card, however long a name in it.
//
// An item is its picture's preview (FilePreview), a square, or its
// document's card (FileCard), with its remove control, the kit's small
// round outline, on its upper right corner. While it is prepared, the
// spinner stands in its lower left corner, or in its card's icon's place,
// and while it is uploaded, its progress; a failed item is a button that
// retries it, with the kit's focus ring, the retry's mark in its place. A
// screen reader hears each item's name and state, and each control by its
// name and the item's. An item removed by the keyboard gives the focus to
// the next item's remove control, or else the one before, or else, the
// tray empty, says so (`emptied`), for the box to give it to the control
// that attaches files.
import { RotateCwIcon, XIcon } from '@lucide/vue'
import { unrefElement } from '@vueuse/core'
import { computed, nextTick, type ComponentPublicInstance } from 'vue'
import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import { Progress } from '@/components/ui/progress'
import { Spinner } from '@/components/ui/spinner'
import { store } from '../app'
import { FOCUS } from '../lib/tiles'
import type { Item } from '../lib/tray'
import { W } from '../lib/words'
import FileCard from './FileCard.vue'
import FilePreview from './FilePreview.vue'

const emit = defineEmits<{ emptied: [] }>()

const tray = store.tray
const sentences = computed(() => [...tray.state.sentences, ...tray.state.items.flatMap((item) => (item.failure ? [item.failure] : []))])

// What a screen reader hears of an item's state.
const STATE = { preparing: W.files.preparing, uploading: W.files.uploading, arrived: W.files.arrived, failed: W.files.failed }
const failed = (item: Item) => item.status === 'failed'
// The disc an item's mark stands on over its picture.
const DISC = 'flex size-6 items-center justify-center rounded-full bg-card shadow-control'

// Each item's remove control, by the item's key.
const removers = new Map<string, HTMLElement>()
function kept(key: string, control: Element | ComponentPublicInstance | null) {
  const element = unrefElement(control as ComponentPublicInstance | null)
  if (element instanceof HTMLElement) removers.set(key, element)
  else removers.delete(key)
}

// Removes an item; by the keyboard, a click of no pointer's, the focus
// goes on to the next remove control, or the one before, or the box's.
function remove(item: Item, event: MouseEvent) {
  const at = tray.state.items.indexOf(item)
  tray.remove(item.key)
  if (event.detail !== 0) return
  const next = tray.state.items[at] ?? tray.state.items[at - 1]
  void nextTick(() => {
    if (next) removers.get(next.key)?.focus()
    else emit('emptied')
  })
}
</script>

<template>
  <div v-if="tray.state.items.length || sentences.length" data-testid="file-tray" class="flex min-w-0 flex-col gap-1 px-2 pt-2">
    <ul v-if="tray.state.items.length" role="list" :aria-label="W.files.tray" class="flex gap-2 overflow-x-auto overscroll-x-contain pt-1.5 pr-2 pb-1 pl-1">
      <li v-for="item in tray.state.items" :key="item.key" data-testid="tray-item" :data-state="item.status" class="relative flex shrink-0">
        <component
          :is="failed(item) ? 'button' : 'div'"
          data-testid="tray-face"
          :type="failed(item) ? 'button' : undefined"
          :aria-label="failed(item) ? W.files.retry(item.name) : undefined"
          :class="['relative flex rounded-well text-left', failed(item) && FOCUS]"
          @click="tray.retry(item.key)"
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
                <RotateCwIcon v-else data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
              </span>
            </span>
          </template>
          <FileCard v-else :name="item.name" :type="item.type" :bytes="item.bytes" tone="tray" short class="h-16 w-48 rounded-well py-2 pr-9">
            <template v-if="item.status !== 'arrived'" #mark>
              <Spinner v-if="item.status === 'preparing'" />
              <Progress v-else-if="item.status === 'uploading'" data-testid="tray-progress" :model-value="item.sent" :label="W.files.uploading" />
              <RotateCwIcon v-else data-testid="tray-mark" class="size-icon-sm text-destructive" aria-hidden="true" />
            </template>
          </FileCard>
        </component>
        <Button
          :ref="(control) => kept(item.key, control)"
          data-testid="tray-remove"
          variant="outline"
          size="round-small"
          type="button"
          class="absolute -top-1.5 -right-1.5 text-muted-foreground"
          :aria-label="W.files.remove(item.name)"
          @click="(event: MouseEvent) => remove(item, event)"
        >
          <XIcon aria-hidden="true" />
        </Button>
      </li>
    </ul>
    <FieldError v-if="sentences.length" data-testid="tray-sentences" class="px-1 wrap-anywhere" :errors="sentences" />
  </div>
</template>
