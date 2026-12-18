<script setup lang="ts">
// ConnectionSummary: what a server of the Connections group is, at the
// head of its row: its name, then its type with its program's name and
// argument count, or its URL's host, as "Local program · uvx, 5 arguments"
// or "URL · example.com". `control` begins the ids of its row's parts.
import type { FoundServer, OwnServer } from '../lib/connections'
import { computed } from 'vue'
import { ItemDescription, ItemTitle } from '@/components/ui/item'
import { W } from '../lib/words'
import Subject from './Subject'
import VisibleText from './VisibleText'

const props = defineProps<{ server: OwnServer | FoundServer; control: string }>()
const C = W.connections

const kind = computed(() => (props.server.kind === 'program' ? C.program : props.server.kind === 'url' ? C.url : C.unknownKind))
// What follows the type: the program's name and its argument count, or the
// URL's host. Null when there is neither.
const thing = computed((): { code: string; after: string } | null => {
  const server = props.server
  if (server.kind === 'program' && server.command !== null) return { code: server.command, after: server.arguments ? C.argumentCount(server.arguments) : '' }
  if (server.kind === 'url' && server.host !== null) return { code: server.host, after: '' }
  return null
})
</script>

<template>
  <ItemTitle :id="`${control}-name`" data-testid="connection-name"><VisibleText :text="server.name" ascii /></ItemTitle>
  <ItemDescription data-testid="connection-thing">{{ kind }}<template v-if="thing">{{ C.between }}<Subject :text="thing.code" />{{ thing.after }}</template></ItemDescription>
</template>
