<script setup lang="ts">
// AgentPortrait: the agent's portrait, a round frame with a plain ring 4px
// outside it, at every size. The frame shows the agent's photo, if one is
// set, over .portrait-niche, a lit background holding the agent's initial.
// The initial shows while there is no photo, while it loads, and if it
// fails to load. The portrait is aria-hidden: the agent's name is always
// given beside it.
//
// The photo is requested by the version the names carry, unless `photo`
// gives another. A photo that failed to load is tried again at the App's
// next refresh.
import { computed, ref } from 'vue'
import { store } from '../app'
import { photoPath } from '../lib/photo'

const props = defineProps<{
  name: string
  // One of five sizes: ConversationTop, Settings, the conversation's
  // opening, the first start (NamesForm), and beside the agent's
  // description in a permission request.
  size: 'top' | 'settings' | 'opening' | 'names' | 'request'
  // The photo version, or null for no photo. When omitted, the version
  // the names carry.
  photo?: string | null
}>()

const version = computed(() => (props.photo !== undefined ? props.photo : (store.state.names?.photo ?? null)))
// The photo version that failed to load, and the refresh count at the
// time. The initial is shown instead until the next refresh.
const failed = ref<{ version: string | null; refreshes: number } | null>(null)
const photoSrc = computed(() => {
  const shown = version.value
  if (!shown) return null
  const before = failed.value
  if (before && before.version === shown && before.refreshes === store.photoRefreshes.count) return null
  return photoPath(shown)
})
function loadFailed() {
  failed.value = { version: version.value, refreshes: store.photoRefreshes.count }
}

// The name's first letter or digit, capitalised.
const initial = computed(() => {
  const name = props.name.trim()
  const graphemes =
    typeof Intl !== 'undefined' && 'Segmenter' in Intl
      ? [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(name)].map((part) => part.segment)
      : [...name]
  const first = graphemes.find((each) => /[\p{L}\p{N}]/u.test(each)) ?? ''
  return first.toLocaleUpperCase()
})
</script>

<template>
  <span data-testid="agent-portrait" :data-size="size" class="portrait" :class="`portrait-${size}`" aria-hidden="true">
    <span data-testid="portrait-fallback" class="portrait-niche"><span data-testid="portrait-initial" class="portrait-initial">{{ initial }}</span></span>
    <img v-if="photoSrc" :key="photoSrc" data-testid="portrait-photo" class="portrait-photo" :src="photoSrc" alt="" decoding="async" @error="loadFailed" />
  </span>
</template>
