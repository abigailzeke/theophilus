<script setup lang="ts">
// ReplyText: a reply rendered as Markdown by lib/markdown.ts, which keeps
// it from running, loading or drawing anything of its own, and drawn as an
// instant messenger draws a run of messages: one tile to each part the
// reply is cut into, its Markdown set as a tile's is (lib/tiles.ts). While
// the reply is `arriving`, only the blocks whose kind is sure are drawn,
// and its first `sure` characters, so no tile drawn is taken away. Quiet,
// an earlier session's reply, its tiles are the pale ones, and its words,
// links and marks take their grey.
//
// While `more` of it is to come, the three dots stand after its last tile,
// in a tile of their own, where its next words will stand. Before any tile
// they are the reply's first. Given `drawn`, its first `drawn` tiles alone
// are drawn.
//
// The tiles are for the eye alone: the reply is one message, named once by
// whoever draws it, and reply-text holds its words alone.
import { computed } from 'vue'
import { TypingDots } from '@/components/ui/typing-dots'
import { replyTiles } from '../lib/markdown'
import { PROSE } from '../lib/tiles'
import AgentTile from './AgentTile.vue'

const props = defineProps<{ text: string; quiet?: boolean; arriving?: boolean; sure?: number; more?: boolean; drawn?: number }>()

const tiles = computed(() => {
  const cut = replyTiles(props.text, !props.arriving, props.sure)
  // A whole reply with no block to draw, as one that is a horizontal rule
  // alone, keeps one empty tile.
  return cut.length || props.arriving ? cut.slice(0, props.drawn) : ['']
})
</script>

<template>
  <div v-if="tiles.length || more" data-testid="reply-text" class="flex min-w-0 flex-col items-start gap-1">
    <AgentTile v-for="(html, index) in tiles" :key="index" data-testid="reply-tile" :quiet="quiet" :first="index === 0">
      <div v-if="html" :class="PROSE" v-html="html"></div>
    </AgentTile>
    <AgentTile v-if="more" data-testid="typing" aria-hidden="true" :first="!tiles.length"><TypingDots /></AgentTile>
  </div>
</template>
