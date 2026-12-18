<script setup lang="ts">
// AppNote: the App's own note in the conversation, as A draws it: an
// outline on the ground, centred, in the App's small words, its line
// sealed and never beside a portrait, so that no message can take its form;
// as wide as its words, up to the note's width. Its tone is the App's grey,
// or the warning's amber for what failed or was refused. The default slot
// is its line, after the seal, its handle given by `says`; the `after` slot
// stands under the line: a command, a sentence, a control. A note of its
// line alone may be `as` a paragraph, its line then a span in it, so that
// a screen reader hears one paragraph.
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import AppSeal from './AppSeal.vue'

const props = withDefaults(defineProps<{ tone?: 'plain' | 'warning'; says?: string; as?: 'div' | 'p'; class?: HTMLAttributes['class'] }>(), { tone: 'plain', says: undefined, as: 'div', class: undefined })
const tone = () => (props.tone === 'warning' ? 'text-warning' : 'text-muted-foreground')
const line = () => (props.as === 'p' ? 'span' : 'p')
</script>

<template>
  <component
    :is="as"
    :class="cn('flex max-w-note flex-col items-center gap-1 self-center rounded-notice border border-app-edge bg-app-fill px-4 py-2 text-center font-heading text-sm', tone(), props.class)"
  >
    <component :is="line()" :data-testid="says" class="max-w-full wrap-anywhere"><AppSeal line :class="props.tone === 'warning' && 'text-warning'" /><slot /></component>
    <slot name="after" />
  </component>
</template>
