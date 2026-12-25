<script setup lang="ts">
// UserText: the words of a message of the user's, drawn in its one tile
// with a reply's formatting by lib/markdown.ts, which reads her marks as it
// reads a reply's, loses nothing she typed, and keeps her words from
// running or loading anything. Set as a reply's Markdown is (lib/tiles.ts),
// but that every line break and space of hers stands where she put it: two
// paragraphs with no room between them but the lines she left blank.
//
// On her green tile her marks take the tile's own colour, since A's greys
// and its sunken fill do not read there (the theme's prose-user-tile).
// Quiet, an earlier session's message, they are a reply's, on the pale one.
import { computed } from 'vue'
import { messageHtml } from '../lib/markdown'
import { PROSE } from '../lib/tiles'

const props = defineProps<{ text: string; quiet?: boolean }>()

const TYPED =
  'prose-p:whitespace-pre-wrap prose-li:[&>div]:whitespace-pre-wrap [&>p+p]:-mt-2 prose-blockquote:[&>p+p]:mt-0 prose-li:[&>p+p]:mt-0'

const html = computed(() => messageHtml(props.text))
</script>

<template>
  <div data-testid="user-text" :class="[PROSE, TYPED, !quiet && 'prose-user-tile']" v-html="html"></div>
</template>
