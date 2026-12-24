<script setup lang="ts">
// ReplyText: a reply rendered as Markdown by lib/markdown.ts, which keeps
// it from running, loading or drawing anything of its own, and drawn as an
// instant messenger draws a run of messages: one tile to each part the
// reply is cut into, its Markdown set by the typography plugin in A's
// colours (the theme's prose-tile) and A's rhythm. While the reply is
// `arriving`, only the blocks whose kind is sure are drawn, and its first
// `sure` characters, so no tile drawn is taken away. Quiet, an earlier
// session's reply, its tiles are the pale ones, and its words, links and
// marks take their grey.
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
import AgentTile from './AgentTile.vue'

const props = defineProps<{ text: string; quiet?: boolean; arriving?: boolean; sure?: number; more?: boolean; drawn?: number }>()

const tiles = computed(() => {
  const cut = replyTiles(props.text, !props.arriving, props.sure)
  // A whole reply with no block to draw, as one that is a horizontal rule
  // alone, keeps one empty tile.
  return cut.length || props.arriving ? cut.slice(0, props.drawn) : ['']
})

// A's rhythm for a reply's Markdown inside a tile: the tile's own size and
// leading; its blocks a column 8 apart, their own margins none, and so the
// blocks of a quotation; a list's items 4 apart, and so the blocks of an
// item; a link in the weight of the words it stands in; a quotation as a
// messenger draws one, its bar and its grey alone, with no italics, weight
// or quotation marks of its own; code in a sunken pill with no backticks;
// and wells at A's corner.
const PROSE =
  'prose prose-tile flex max-w-none flex-col gap-2 text-base prose-p:my-0 prose-ul:my-0 prose-ol:my-0 prose-li:my-1 prose-li:[&>*+*]:mt-1 prose-pre:my-0 prose-pre:rounded-well prose-blockquote:my-0 prose-blockquote:font-normal prose-blockquote:not-italic prose-blockquote:[quotes:none] prose-blockquote:[&>*+*]:mt-2 prose-table:my-0 prose-a:[font-weight:inherit] prose-code:rounded-xs prose-code:bg-sunken prose-code:px-1 prose-code:font-normal prose-code:before:content-none prose-code:after:content-none'
</script>

<template>
  <div v-if="tiles.length || more" data-testid="reply-text" class="flex min-w-0 flex-col items-start gap-1">
    <AgentTile v-for="(html, index) in tiles" :key="index" data-testid="reply-tile" :quiet="quiet" :first="index === 0">
      <div v-if="html" :class="PROSE" v-html="html"></div>
    </AgentTile>
    <AgentTile v-if="more" data-testid="typing" aria-hidden="true" :first="!tiles.length"><TypingDots /></AgentTile>
  </div>
</template>
