<script setup lang="ts">
// FileCard: a document as a card: its icon, then its name over its type
// and size, side by side in the small words. In the conversation it is a
// tile of whoever sent it, as A draws theirs: her green, his white tile
// with its hairline, or an earlier session's pale grey; in the tray, an
// item on the box's card, on the sunken fill, its name on one line
// (`short`). The icon's place may be given another mark, as the tray gives
// an item's progress.
import { FileTextIcon } from '@lucide/vue'
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { W } from '../lib/words'

const props = defineProps<{ name: string; type: string; bytes: number; tone: 'user' | 'agent' | 'quiet' | 'tray'; short?: boolean; class?: HTMLAttributes['class'] }>()

// Each tone's tile, and its facts' words.
const TONES = {
  user: { tile: 'border-transparent bg-user-tile text-user-tile-foreground', facts: '' },
  agent: { tile: 'border-agent-tile-edge bg-agent-tile text-agent-tile-foreground', facts: 'text-muted-foreground' },
  quiet: { tile: 'border-transparent bg-muted text-muted-foreground', facts: '' },
  tray: { tile: 'border-border-subtle bg-sunken text-foreground', facts: 'text-muted-foreground' },
}
</script>

<template>
  <span data-testid="file-card" :class="cn('flex min-w-0 items-center gap-3 rounded-tile border px-3.5 py-2.5 text-left', TONES[props.tone].tile, props.class)">
    <span data-testid="file-mark" class="flex size-icon shrink-0 items-center justify-center">
      <slot name="mark"><FileTextIcon class="size-icon" aria-hidden="true" /></slot>
    </span>
    <span class="flex min-w-0 flex-col">
      <span data-testid="file-name" :class="['text-sm font-medium wrap-anywhere', props.short ? 'truncate' : 'line-clamp-2']">{{ props.name }}</span>
      <span data-testid="file-facts" :class="['text-xs tabular-nums', TONES[props.tone].facts]">{{ W.files.facts(W.files.type(props.type), W.files.size(props.bytes)) }}</span>
    </span>
  </span>
</template>
