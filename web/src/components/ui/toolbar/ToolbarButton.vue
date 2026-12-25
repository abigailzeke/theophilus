<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { ButtonVariants } from '@/components/ui/button'
import { ToolbarButton } from 'reka-ui'
import { Button } from '@/components/ui/button'

// A control of a Toolbar: the kit's Button, as its caller asks for it, on the
// bar's one stop of the Tab key.
const props = defineProps<{
  variant?: ButtonVariants['variant']
  size?: ButtonVariants['size']
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <ToolbarButton as-child>
    <Button type="button" v-bind="props">
      <slot />
    </Button>
  </ToolbarButton>
</template>
