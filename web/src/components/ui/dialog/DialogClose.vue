<script setup lang="ts">
import { XIcon } from '@lucide/vue'
import { inject } from 'vue'
import { Button } from '@/components/ui/button'
import { DIALOG } from '.'

// The control that closes the dialog it stands in: the kit's round outline
// Button with a cross, named by its caller, since a cross says nothing to a
// screen reader. It is held while its dialog is.
const props = defineProps<{ label: string }>()

const { held, close } = inject(DIALOG)!
</script>

<template>
  <Button variant="outline" size="round" type="button" :aria-label="props.label" :aria-disabled="held ? 'true' : undefined" @click="close()">
    <XIcon aria-hidden="true" />
  </Button>
</template>
