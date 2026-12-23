<script setup lang="ts">
// ReaderShare: the reader's share control, written once for both places it
// stands (lib/reader.ts, shareStands()): round, named by what it does, in
// the frame's top, in the variant the top gives it; and with its words,
// `size` default, as the one control of a document too large to draw. It
// is the kit's ShareControl, a link to the file's bytes, which shared()
// stops where the file goes to the share sheet, handing it the bytes the
// reading holds at the press, read there and kept nowhere else. Whether it
// shares is the reader's, asked once as the file was opened. Where it
// shares and the bytes are not yet in hand, it is not ready.
import { computed } from 'vue'
import { ShareControl } from '@/components/ui/share'
import { shared } from '../lib/open'
import { bytesOf, type Reader } from '../lib/reader'
import { W } from '../lib/words'

const props = withDefaults(defineProps<{ reader: Reader; variant?: 'outline' | 'ghost'; size?: 'round' | 'default' }>(), { variant: 'outline', size: 'round' })

const file = computed(() => props.reader.state.file)
const sharing = computed(() => props.reader.state.sharing)
const ready = computed(() => sharing.value === 'tab' || bytesOf(props.reader.reading.value) !== null)

function share(event: MouseEvent) {
  const bytes = bytesOf(props.reader.reading.value)
  if (file.value) void shared(event, file.value, { bytes: bytes ?? undefined, sharing: sharing.value })
}
</script>

<template>
  <ShareControl
    v-if="file"
    :href="file.address"
    :opens="sharing"
    :variant="props.variant"
    :size="props.size"
    :ready="ready"
    :aria-label="props.size === 'round' ? (sharing === 'share' ? W.files.share(file.name) : W.files.openInTab(file.name)) : undefined"
    @click="share"
  >
    <template v-if="props.size === 'default'">{{ sharing === 'share' ? W.files.shareWords : W.files.openInTabWords }}</template>
  </ShareControl>
</template>
