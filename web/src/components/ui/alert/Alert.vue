<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { AlertVariants } from '.'
import { cn } from '@/lib/utils'
import { alertVariants } from '.'

const props = defineProps<{
  class?: HTMLAttributes['class']
  variant?: AlertVariants['variant']
  // What the band is, which only its caller knows: alert, news that
  // interrupts; status, news that waits its turn; note, words that stand
  // on their own and are not announced.
  role: 'alert' | 'status' | 'note'
}>()
</script>

<template>
  <div
    data-slot="alert"
    :class="cn(alertVariants({ variant }), props.class)"
    :role="role"
  >
    <slot />
  </div>
</template>
