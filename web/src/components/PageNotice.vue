<script setup lang="ts">
// PageNotice: what the page says once, over what it is about, where it
// would otherwise be said on every tile, or of what was asked of it and was
// not kept; and the one control that asks for all of it again, or none where
// there is nothing to ask for (`retries`). While that is being asked for
// (`busy`) the control is held, and says so by a spinner, and to a screen reader
// in the words of an opened panel, so that a press is answered at once. Where the page is narrow for its text the control goes under
// the words, which keep the width that a word needs, and the mark before them
// goes.
import { CircleAlertIcon } from '@lucide/vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { W } from '../lib/words'

withDefaults(defineProps<{ says: string; retries?: boolean; busy?: boolean }>(), { retries: true })
const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <!-- The words alone are the alert a screen reader hears; and that they are
       being asked for again is a status, which stands there empty before. -->
  <Alert variant="destructive" role="note" class="@container rounded-xl">
    <CircleAlertIcon class="@max-[15rem]:hidden" aria-hidden="true" />
    <AlertDescription role="alert" class="@max-[15rem]:col-span-full">{{ says }}</AlertDescription>
    <p class="sr-only" role="status">{{ busy ? W.dashboard.refreshing : '' }}</p>
    <AlertAction v-if="retries" class="@max-[15rem]:col-span-full @max-[15rem]:row-start-2"><Button variant="outline" type="button" class="max-[22rem]:px-3" :aria-disabled="busy ? 'true' : undefined" @click="emit('retry')"><Spinner v-if="busy" />{{ W.tryAgain }}</Button></AlertAction>
  </Alert>
</template>
