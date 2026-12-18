<script setup lang="ts">
// AppNote: the App's own note in the conversation, as A draws it: an
// outline on the ground, centred, in the App's small words, its line
// sealed and never beside a portrait, so that no message can take its form;
// as wide as its words, up to the note's width. Its tone is the App's grey,
// or the warning's amber for what failed or was refused. The default slot
// is its line, after the seal, its handle given by `says`; the `after` slot
// stands under the line: a command, a sentence, a control.
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import AppSeal from './AppSeal.vue'

const props = withDefaults(defineProps<{ tone?: 'plain' | 'warning'; says?: string; class?: HTMLAttributes['class'] }>(), { tone: 'plain', says: undefined, class: undefined })
const tone = () => (props.tone === 'warning' ? 'text-warning' : 'text-muted-foreground')
</script>

<template>
  <div
    :class="cn('flex max-w-note flex-col items-center gap-1 self-center rounded-notice border border-app-edge bg-app-fill px-4 py-2 text-center font-heading text-sm', tone(), props.class)"
  >
    <p :data-testid="says" class="max-w-full wrap-anywhere"><AppSeal line :class="props.tone === 'warning' && 'text-warning'" /><slot /></p>
    <slot name="after" />
  </div>
</template>
