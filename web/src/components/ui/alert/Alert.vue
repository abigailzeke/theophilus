<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { AlertVariants } from '.'
import { cn } from '@/lib/utils'
import { alertVariants } from '.'

const props = defineProps<{
  class?: HTMLAttributes['class']
  variant?: AlertVariants['variant']
  // How the band is announced, which only its caller knows: alert for news
  // that interrupts, status for news that waits its turn, and none for
  // words that stand on their own.
  role?: 'alert' | 'status'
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
