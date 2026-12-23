<script setup lang="ts">
// AgentBio: the agent's bio, read only, under its heading: the profile the
// memory keeps of the agent (lib/bio.ts), read as this is drawn, and drawn
// as the reader draws Markdown (DocumentText). The profile's own headings
// are of the second level, and stand here under this one, of the third.
//
// While it is read it says so beside the spinner, and while the memory
// keeps none it says when there is one: both in one container that stays,
// a status, so that each is said as it arrives. When it could not be read,
// an alert of its own says why, with a way to read it again, which gives
// the focus to the heading as it leaves.
import { CircleAlertIcon } from '@lucide/vue'
import { onMounted, ref } from 'vue'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { api } from '../app'
import { createBio, type BioFailure } from '../lib/bio'
import { W } from '../lib/words'
import DocumentText from './DocumentText.vue'

const props = defineProps<{ agent: string }>()

const TITLE_ID = 'agent-bio'
const FAILED: Record<BioFailure, string> = { memory: W.agent.bioMemory, unreachable: W.agent.bioUnreachable, failed: W.agent.bioFailed }

const { bio, read } = createBio(() => api.agentProfile())
onMounted(read)

const title = ref<HTMLElement | null>(null)
function retry() {
  title.value?.focus({ preventScroll: true })
  void read()
}
</script>

<template>
  <section data-testid="agent-bio" :aria-labelledby="TITLE_ID" class="flex flex-col gap-2">
    <h3 :id="TITLE_ID" ref="title" class="font-heading text-lg font-semibold" tabindex="-1">{{ W.agent.bio }}</h3>
    <div data-testid="bio-outcome" role="status" class="text-sm text-muted-foreground">
      <p v-if="bio.state === 'reading'" data-testid="bio-loading" class="flex items-center gap-2"><Spinner />{{ W.agent.bioLoading }}</p>
      <p v-else-if="bio.state === 'none'" data-testid="bio-none" class="wrap-anywhere">{{ W.agent.bioNone(props.agent) }}</p>
    </div>
    <Alert v-if="bio.state === 'failed'" data-testid="bio-failed" variant="destructive" role="alert">
      <CircleAlertIcon />
      <AlertDescription>{{ FAILED[bio.why] }}</AlertDescription>
      <AlertAction><Button variant="outline" type="button" @click="retry">{{ W.tryAgain }}</Button></AlertAction>
    </Alert>
    <DocumentText v-else-if="bio.state === 'drawn'" data-testid="bio-text" class="wrap-anywhere" :text="bio.text" :deeper="2" />
  </section>
</template>
