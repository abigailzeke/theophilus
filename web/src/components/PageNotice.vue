<script setup lang="ts">
// PageNotice: what the page says once, over what it is about, where it
// would otherwise be said on every tile, or of what was asked of it and was
// not kept; and the one control that asks for all of it again. While that is
// being asked for (`busy`) the control is held, and says so by a spinner, so
// that a press is answered at once.
import { CircleAlertIcon } from '@lucide/vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { W } from '../lib/words'

defineProps<{ says: string; busy?: boolean }>()
const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <!-- The words alone are the alert a screen reader hears. -->
  <Alert variant="destructive" role="note" class="rounded-xl">
    <CircleAlertIcon aria-hidden="true" />
    <AlertDescription role="alert">{{ says }}</AlertDescription>
    <AlertAction><Button variant="outline" type="button" class="max-[22rem]:px-3" :aria-disabled="busy ? 'true' : undefined" @click="emit('retry')"><Spinner v-if="busy" />{{ W.tryAgain }}</Button></AlertAction>
  </Alert>
</template>
