<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockPair, BlockTone } from '.'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { BLOCK_TONES } from '.'
import BlockPairs from './BlockPairs.vue'

// How something stands: the name of what is said, in grey, and the state
// as a badge of its tone at the line's end. A state of more words than the
// line holds wraps inside its badge. What goes with it, such as when it is
// next to change, stands as pairs under a hairline, as a meter's does, or,
// where it is no pair, as a line of words under the badge, in grey, with no
// hairline between the two.
const props = defineProps<{
  label: string
  tone: BlockTone
  text: string
  pairs?: readonly BlockPair[]
  line?: string
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="block-status"
    :class="cn('divide-y divide-border-subtle', props.class)"
  >
    <dl class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-3 text-sm">
      <dt class="text-muted-foreground">
        {{ label }}
      </dt>
      <dd class="ml-auto flex min-w-0">
        <Badge :variant="BLOCK_TONES[tone].variant" class="h-auto min-h-5 shrink rounded-md whitespace-normal">
          <component :is="BLOCK_TONES[tone].icon" aria-hidden="true" class="shrink-0" />
          <bdi class="min-w-0 wrap-anywhere">{{ text }}</bdi>
        </Badge>
      </dd>
      <dd v-if="line && !pairs?.length" data-slot="block-line" class="w-full text-right text-muted-foreground wrap-anywhere">
        <bdi>{{ line }}</bdi>
      </dd>
    </dl>
    <BlockPairs v-if="pairs?.length" :pairs="pairs" />
  </div>
</template>
