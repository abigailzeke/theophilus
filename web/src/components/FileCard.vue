<script setup lang="ts">
// FileCard: a document as a card: its icon, then its name over its type
// and size, side by side in the small words. In the conversation it is a
// tile of whoever sent it, in their tone (lib/tiles.ts): her green, his
// white tile with its hairline, or, in an earlier session, her pale green
// and his pale grey; in the tray, an item on the box's card, on the sunken
// fill, its name on one line (`short`). Its name is isolated, so that no
// mark in it turns the words round it. The icon's place may be given
// another mark, as the tray gives an item's progress.
import { FileTextIcon } from '@lucide/vue'
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { toneClasses, type Tone } from '../lib/tiles'
import { W } from '../lib/words'

const props = defineProps<{ name: string; type: string; bytes: number; tone: Tone | 'tray'; short?: boolean; class?: HTMLAttributes['class'] }>()

// The tray's own fill; and the tones whose facts are in grey, his tile's
// and the tray's, where every other's are in the card's own words.
const TRAY = 'border-border-subtle bg-sunken text-foreground'
const GREY_FACTS = new Set(['agent', 'tray'])
</script>

<template>
  <span data-testid="file-card" :class="cn('flex min-w-0 items-center gap-3 rounded-tile border px-3.5 py-2.5 text-left', props.tone === 'tray' ? TRAY : toneClasses(props.tone), props.class)">
    <span data-testid="file-mark" class="flex size-icon shrink-0 items-center justify-center">
      <slot name="mark"><FileTextIcon class="size-icon" aria-hidden="true" /></slot>
    </span>
    <span class="flex min-w-0 flex-col">
      <span data-testid="file-name" :class="['text-sm font-medium wrap-anywhere', props.short ? 'truncate' : 'line-clamp-2']"><bdi>{{ props.name }}</bdi></span>
      <span data-testid="file-facts" :class="['text-xs tabular-nums', GREY_FACTS.has(props.tone) && 'text-muted-foreground']">{{ W.files.facts(W.files.type(props.type), W.files.size(props.bytes)) }}</span>
    </span>
  </span>
</template>
