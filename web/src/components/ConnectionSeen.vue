<script setup lang="ts">
// ConnectionSeen: what the agent's latest run found of one server of the
// Connections group, under what the server is: its state in a word, as a
// badge in its tone; then its caller's line, such as where to sign in;
// then its tool count, which opens to the tool names as the server gives
// them, or "No tools" for a connected server with none. Claude Code gives
// no tool descriptions, so none are shown. `control` begins the ids of its
// row's parts, and the open state is its caller's, kept by the server's
// name across every read.
import type { Component } from 'vue'
import type { BadgeVariants } from '@/components/ui/badge'
import { stateWord, type SeenServer } from '../lib/connections'
import { CheckIcon, CircleAlertIcon, CircleDashedIcon, CircleOffIcon, ClockIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { ItemDescription } from '@/components/ui/item'
import { W } from '../lib/words'
import Subject from './Subject'

const props = defineProps<{ server: SeenServer; control: string }>()
const open = defineModel<boolean>('open', { default: false })
const C = W.connections

interface Tone { words: string; variant: BadgeVariants['variant']; icon: Component }

// Each state the run names: well in green, wanting in amber, failed in red,
// and on its way or turned off in grey. A state of Claude Code's that the
// App has no words for is shown in Claude Code's word, with its first
// letter in capitals, in grey.
const TONES: Record<string, Tone> = {
  'connected': { words: C.connected, variant: 'default', icon: CheckIcon },
  'needs-auth': { words: C.needsAuth, variant: 'warning', icon: TriangleAlertIcon },
  'failed': { words: C.failed, variant: 'destructive', icon: CircleAlertIcon },
  'pending': { words: C.pending, variant: 'quiet', icon: ClockIcon },
  'disabled': { words: C.disabled, variant: 'quiet', icon: CircleOffIcon },
}

const tone = computed((): Tone | null => {
  const status = props.server.status
  if (status === null) return null
  return Object.hasOwn(TONES, status) ? TONES[status] : { words: stateWord(status), variant: 'quiet', icon: CircleDashedIcon }
})
</script>

<template>
  <Badge v-if="tone" data-testid="connection-state" :variant="tone.variant"><component :is="tone.icon" aria-hidden="true" />{{ tone.words }}</Badge>
  <slot />
  <!-- The count stands in a line of words: the ghost pulled back by its
       padding, so its words line up with theirs, and 4 under it for its
       focus ring before the names it opens to. -->
  <Collapsible v-if="server.tools?.length" v-model:open="open" class="flex flex-col items-start">
    <CollapsibleTrigger as-child>
      <Button :id="`${control}-tools-toggle`" variant="ghost" type="button" class="-ml-3 px-3" :aria-describedby="`${control}-name`">{{ C.tools(server.tools.length) }}<CollapsibleChevron /></Button>
    </CollapsibleTrigger>
    <CollapsibleContent :id="`${control}-tools`" as="ul" class="my-1 flex flex-wrap gap-1.5 text-sm">
      <li v-for="tool in server.tools" :key="tool" class="min-w-0"><Subject :text="tool" /></li>
    </CollapsibleContent>
  </Collapsible>
  <ItemDescription v-else-if="server.status === 'connected'" data-testid="settings-says">{{ C.noTools }}</ItemDescription>
</template>
