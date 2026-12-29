<script setup lang="ts">
// UserText: the words of a message of the user's, drawn in its one tile
// with a reply's formatting by lib/markdown.ts, which reads each line of
// hers by the mark it begins with, loses nothing she typed, and keeps her
// words from running or loading anything. Set as a reply's Markdown is
// (lib/tiles.ts), but that every line break and space of hers stands where
// she put it: the lines she left blank, each of a line's height, are all
// the room between what stands on either side of them, and two paragraphs
// with none between them have no room at all. Each line has the direction of
// its own words, so that one in Arabic begins at the right and one in English
// under it at the left, whatever the page's is; a quotation's bar and a block
// of code keep the page's, and so does all that stands in an item of a list,
// since WebKit draws the item's mark by where its words begin, and would draw
// that of one in Arabic over them or outside the tile.
//
// On her green tile her marks take the tile's own colour, and code a bed of
// that green sunken, since A's greys and its sunken fill do not read there
// (the theme's prose-user-tile). Quiet, an earlier session's message, they
// are a reply's, on the pale one, but for code's bed, which is that green's.
import { computed } from 'vue'
import { messageHtml } from '../lib/markdown'
import { PROSE } from '../lib/tiles'

const props = defineProps<{ text: string; quiet?: boolean }>()

const TYPED =
  'prose-p:whitespace-pre-wrap prose-p:[unicode-bidi:plaintext] [&_div]:whitespace-pre-wrap [&_div]:[unicode-bidi:plaintext] prose-li:[&_p]:[unicode-bidi:normal] prose-li:[&_div]:[unicode-bidi:normal] [&>div]:-my-2 [&>p+p]:-mt-2 prose-blockquote:[&>div]:mt-0 prose-blockquote:[&>div]:-mb-2 prose-blockquote:[&>p+p]:mt-0 prose-li:[&>p+p]:mt-0'

const html = computed(() => messageHtml(props.text))
</script>

<template>
  <div data-testid="user-text" :class="[PROSE, TYPED, quiet ? 'prose-user-tile-quiet' : 'prose-user-tile']" v-html="html"></div>
</template>
