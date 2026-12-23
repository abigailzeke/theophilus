<script setup lang="ts">
// AgentDialog: who the agent is, in the kit's dialog, which its portrait at
// the top of the conversation opens: its portrait, large, its name, by
// which the dialog is named, and the controls of its photo (PhotoControl).
// A photo changed here is in every portrait at once, since each takes it
// from the names the App holds.
//
// It asks nothing, so a press on the dimmed page closes it; but while a
// photo is being set or removed it is held open, so that a failure is
// always said.
import { computed, ref } from 'vue'
import { Dialog, DialogBody, DialogClose, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { store } from '../app'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import PhotoControl from './PhotoControl.vue'

const open = defineModel<boolean>('open', { required: true })

const names = computed(() => store.state.names)
const agent = computed(() => names.value?.agent ?? '')
const isPhotoBusy = ref(false)
</script>

<template>
  <Dialog v-model:open="open" data-testid="agent-dialog" scrim-closes :held="isPhotoBusy">
    <DialogHeader>
      <DialogClose data-testid="agent-close" :label="W.agent.close" />
    </DialogHeader>
    <DialogBody data-testid="agent-body" class="flex flex-col items-center gap-3 text-center">
      <AgentPortrait :name="agent" size="dialog" />
      <DialogTitle data-testid="agent-name"><bdi>{{ agent }}</bdi></DialogTitle>
      <PhotoControl :photo="names?.photo ?? null" @busy="isPhotoBusy = $event" />
    </DialogBody>
  </Dialog>
</template>
