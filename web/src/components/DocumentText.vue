<script setup lang="ts">
// DocumentText: Markdown drawn whole, as a document, by the renderer the
// replies use (lib/markdown.ts, documentHtml()), in the typography of a
// reply's tile set for a page: A's colours (prose-tile), its headings in
// A's weight and the theme's sizes, and its code in wells of the muted
// fill, which reads on the page's ground in both themes, where a reply's
// sunken one reads on his tile. The reader draws a file by it, and
// AgentBio the agent's bio.
//
// A document that stands under a heading of the page is drawn with its own
// headings `deeper` by as many levels as it is given, so that none of them
// is drawn or heard above that one.
//
// A link to a heading of the document brings that heading to the upper
// edge of what is seen of its scroller, where the scroller's padding
// stands, and gives it the focus, with no change to the page's address.
import { computed, ref } from 'vue'
import { documentHtml } from '../lib/markdown'

const props = withDefaults(defineProps<{ text: string; deeper?: number }>(), { deeper: 0 })

// A reply's typography, set for a page: the prose's own rhythm, A's colours
// and weights, the theme's sizes, and code in muted wells, its code a block
// in its well, so that its first line stands where the others do.
const PROSE =
  'prose prose-tile max-w-none text-base prose-headings:font-semibold prose-h1:text-2xl prose-h2:text-xl prose-h3:text-lg prose-h4:text-base prose-a:font-normal prose-pre:rounded-well prose-pre:bg-muted prose-pre:*:block prose-code:rounded-xs prose-code:bg-muted prose-code:px-1 prose-code:font-normal prose-code:before:content-none prose-code:after:content-none'

const html = computed(() => documentHtml(props.text, props.deeper))
const root = ref<HTMLElement | null>(null)

function follow(event: MouseEvent) {
  const link = event.target instanceof Element ? event.target.closest('a[href^="#"]') : null
  if (!link) return
  event.preventDefault()
  const heading = document.getElementById(link.getAttribute('href')!.slice(1))
  if (!heading || !root.value?.contains(heading)) return
  heading.scrollIntoView({ block: 'start' })
  heading.focus({ preventScroll: true })
}
</script>

<template>
  <div ref="root" :class="PROSE" @click="follow" v-html="html"></div>
</template>
