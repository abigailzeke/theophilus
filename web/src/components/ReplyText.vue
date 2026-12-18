<script setup lang="ts">
// ReplyText: a reply rendered as Markdown by lib/markdown.ts, which keeps
// it from running, loading or drawing anything of its own, and drawn as an
// instant messenger draws a run of messages: one tile to each part the
// reply is cut into, the first with its corner toward the agent. What the
// slot holds ends the last tile, as the typing indicator does while the
// reply is written, and a reply with no words yet is one tile that holds
// the slot alone. Quiet, an earlier session's reply, its tiles are the
// pale ones, with no corner toward the agent, whose portrait is not drawn.
//
// The tiles are for the eye alone: the reply is one message, named once
// by whoever draws it, and nothing here speaks for a tile.
//
// The Markdown inside a tile keeps the old stylesheet's `.reply` rules
// until the reply's typography is set by the framework.
import { computed } from 'vue'
import { replyTiles } from '../lib/markdown'
import { cn } from '@/lib/utils'

const props = defineProps<{ text: string; quiet?: boolean }>()
const tiles = computed(() => {
  const cut = replyTiles(props.text)
  return cut.length ? cut : ['']
})

const tile = (index: number) =>
  cn(
    'min-w-0 max-w-full rounded-tile border px-3.5 py-2.5 text-base wrap-anywhere',
    props.quiet ? 'border-transparent bg-muted text-muted-foreground' : 'border-agent-tile-edge bg-agent-tile text-agent-tile-foreground',
    !props.quiet && index === 0 && 'rounded-tl-tile-tail',
  )
</script>

<template>
  <div data-testid="reply-text" class="flex min-w-0 flex-col items-start gap-1">
    <div v-for="(html, index) in tiles" :key="index" data-testid="reply-tile" :class="tile(index)">
      <div v-if="html" class="reply" v-html="html"></div>
      <slot v-if="index === tiles.length - 1" />
    </div>
  </div>
</template>
