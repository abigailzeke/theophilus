<script setup lang="ts">
// ReplyText: a reply rendered as Markdown by lib/markdown.ts, which keeps
// it from running, loading or drawing anything of its own.
import { computed } from 'vue'
import { renderMarkdown } from '../lib/markdown'

const props = defineProps<{ text: string }>()
const html = computed(() => renderMarkdown(props.text))
</script>

<template>
  <div data-testid="reply-text" class="reply" v-html="html"></div>
</template>
