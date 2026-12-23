<script setup lang="ts">
// AgentDialog: who the agent is, in the kit's dialog, which its portrait at
// the top of the conversation opens: its portrait, large, its name, by
// which the dialog is named, the controls of its photo (PhotoControl), and
// its bio (AgentBio), which is read each time the dialog opens. A photo
// changed here is in every portrait at once, since each takes it from the
// names the App holds.
import { computed } from 'vue'
import { Dialog, DialogBody, DialogClose, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { store } from '../app'
import { W } from '../lib/words'
import AgentBio from './AgentBio.vue'
import AgentPortrait from './AgentPortrait.vue'
import PhotoControl from './PhotoControl.vue'

const open = defineModel<boolean>('open', { required: true })

const names = computed(() => store.state.names)
const agent = computed(() => names.value?.agent ?? '')
</script>

<template>
  <Dialog v-model:open="open" data-testid="agent-dialog">
    <DialogHeader>
      <DialogClose data-testid="agent-close" :label="W.agent.close" />
    </DialogHeader>
    <DialogBody data-testid="agent-body" class="flex flex-col gap-6">
      <div data-testid="agent-figure" class="flex flex-col items-center gap-3 text-center">
        <AgentPortrait :name="agent" size="dialog" />
        <DialogTitle data-testid="agent-name"><bdi>{{ agent }}</bdi></DialogTitle>
        <PhotoControl :photo="names?.photo ?? null" />
      </div>
      <AgentBio :agent="agent" />
    </DialogBody>
  </Dialog>
</template>
