<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ExternalLinkIcon, ShareIcon } from '@lucide/vue'
import { Button } from '@/components/ui/button'

// The share control: a link to a file's bytes, which opens them in a new
// tab, with no opener and no referrer. It is drawn as the kit's outline
// Button, round with its mark alone, or a pill with its mark before its
// words, and its mark says what it does on this device: the share mark
// where its caller hands the file to the share sheet, stopping the link,
// and the new tab's mark where the link opens. Its caller names it where
// its mark stands alone, since a mark says nothing to a screen reader.
const props = withDefaults(
  defineProps<{
    href: string
    opens: 'share' | 'tab'
    size?: 'round' | 'default'
    class?: HTMLAttributes['class']
  }>(),
  { size: 'round' },
)
</script>

<template>
  <Button as="a" variant="outline" :size="props.size" :href="props.href" target="_blank" rel="noopener noreferrer" :class="props.class">
    <ShareIcon v-if="props.opens === 'share'" aria-hidden="true" />
    <ExternalLinkIcon v-else aria-hidden="true" />
    <slot />
  </Button>
</template>
