<script setup lang="ts">
// AgentBio: the agent's bio, read only, under its heading: the profile the
// memory keeps of the agent, as the reading it is given stands
// (lib/bio.ts), drawn as the reader draws Markdown (DocumentText), its own
// headings under this one.
//
// While it is read it says so beside the spinner, and while the memory
// keeps none it says when there is one: both in one container that stays,
// a status, so that each is said as it arrives. When it could not be read,
// an alert of its own says why, with a way to read it again, which gives
// the focus to the heading as it leaves.
import { CircleAlertIcon } from '@lucide/vue'
import { computed, ref } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import type { BioFailure, BioReading } from '../lib/bio'
import { W } from '../lib/words'
import DocumentText from './DocumentText.vue'

const props = defineProps<{ agent: string; bio: BioReading }>()

const TITLE_ID = 'agent-bio'
const FAILED: Record<BioFailure, string> = { memory: W.agent.bioMemory, unreachable: W.agent.bioUnreachable, failed: W.agent.bioFailed }

const reading = computed(() => props.bio.reading.value)

const title = ref<HTMLElement | null>(null)
function retry() {
  title.value?.focus({ preventScroll: true })
  void props.bio.read()
}
</script>

<template>
  <section data-testid="agent-bio" :aria-labelledby="TITLE_ID" class="flex flex-col gap-2">
    <h3 :id="TITLE_ID" ref="title" class="font-heading text-lg font-semibold" tabindex="-1">{{ W.agent.bio }}</h3>
    <div>
      <div data-testid="bio-outcome" role="status" class="text-sm text-muted-foreground">
        <p v-if="reading.state === 'reading'" data-testid="bio-loading" class="flex items-center gap-2"><Spinner />{{ W.agent.bioLoading }}</p>
        <p v-else-if="reading.state === 'none'" data-testid="bio-none" class="wrap-anywhere">{{ W.agent.bioNone(props.agent) }}</p>
      </div>
      <Alert v-if="reading.state === 'failed'" data-testid="bio-failed" variant="destructive" role="alert">
        <CircleAlertIcon />
        <AlertDescription>{{ FAILED[reading.why] }}</AlertDescription>
        <AlertAction><Button variant="outline" type="button" @click="retry">{{ W.tryAgain }}</Button></AlertAction>
      </Alert>
      <DocumentText v-else-if="reading.state === 'drawn'" data-testid="bio-text" class="wrap-anywhere" :text="reading.text" :under="3" />
    </div>
  </section>
</template>
