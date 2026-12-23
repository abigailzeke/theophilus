<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { ButtonVariants } from '@/components/ui/button'
import { ExternalLinkIcon, ShareIcon } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'

// The share control: a link to a file's bytes, which opens them in a new
// tab, with no opener and no referrer. It is drawn as the kit's Button,
// outline unless its caller names another variant, round with its mark
// alone, or a pill with its mark before its words, and its mark says what
// it does on this device: the share mark where its caller hands the file to
// the share sheet, stopping the link, and the new tab's mark where the link
// opens. Its caller names it where its mark stands alone, since a mark says
// nothing to a screen reader.
// Not `ready`, as while the bytes it shares are still on their way, it is
// held by aria-disabled, as the kit holds a control, takes no press, and
// shows the kit's spinner in its mark's place.
const props = withDefaults(
  defineProps<{
    href: string
    opens: 'share' | 'tab'
    variant?: ButtonVariants['variant']
    size?: 'round' | 'default'
    ready?: boolean
    class?: HTMLAttributes['class']
  }>(),
  { variant: 'outline', size: 'round', ready: true },
)
</script>

<template>
  <Button
    as="a"
    :variant="props.variant"
    :size="props.size"
    :href="props.href"
    target="_blank"
    rel="noopener noreferrer"
    :aria-disabled="props.ready ? undefined : 'true'"
    :aria-busy="props.ready ? undefined : 'true'"
    :class="props.class"
  >
    <Spinner v-if="!props.ready" />
    <ShareIcon v-else-if="props.opens === 'share'" aria-hidden="true" />
    <ExternalLinkIcon v-else aria-hidden="true" />
    <slot />
  </Button>
</template>
