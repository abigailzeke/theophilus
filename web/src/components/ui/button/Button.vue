<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import type { ButtonVariants } from '.'
import { BUBBLE } from '@/components/ui/bubble'
import { GLASS } from '@/components/ui/glass'
import { refuseWhenHeld } from '@/components/ui/held'
import { cn } from '@/lib/utils'
import { Primitive } from 'reka-ui'
import { computed, inject } from 'vue'
import { buttonVariants } from '.'

interface Props extends PrimitiveProps {
  variant?: ButtonVariants['variant']
  size?: ButtonVariants['size']
  class?: HTMLAttributes['class']
}

const props = withDefaults(defineProps<Props>(), {
  as: 'button',
})

// The one control of a Bubble stands on the bubble's face, which any other
// variant's own ground would cover.
const bubble = inject(BUBBLE, null)
// A control in a Glass stands on the glass, in the same way.
const glass = inject(GLASS, null)
const drawnAs = computed(() => (glass ? 'glass' : bubble?.value ? 'ghost' : props.variant))
</script>

<template>
  <Primitive
    data-slot="button"
    :data-variant="drawnAs"
    :data-size="size"
    :as="as"
    :as-child="asChild"
    :class="cn(buttonVariants({ variant: drawnAs, size }), props.class)"
    @click.capture="refuseWhenHeld"
    @keydown.capture="refuseWhenHeld"
  >
    <slot />
  </Primitive>
</template>
