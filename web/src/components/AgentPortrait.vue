<script setup lang="ts">
// AgentPortrait: the agent's portrait, a circle at every size. It shows
// the agent's photo, if one is set, over the niche, a lit ground holding
// the agent's initial. The initial shows while there is no photo, while
// it loads, and if it fails to load. The portrait is aria-hidden: the
// agent's name is always given beside it.
//
// The photo is requested by the version the names carry, unless `photo`
// gives another. A version that failed to load is noted in the store, so
// that no portrait asks for it again until the App's next refresh, or
// until the photo is set again.
import { computed } from 'vue'
import { store } from '../app'
import { photoPath } from '../lib/photo'

type Size = 'top' | 'settings' | 'opening' | 'names' | 'dialog' | 'request'

// Each size's width, as A draws the portrait there: Settings and the
// opening take the opening's, the first start and the agent's dialog the
// first start's, and the request the one A drew beside a message, which
// only the request wears now. The initial is 0.42 of the
// portrait's own width at every size (42cqw), and a hairline of ink at 8%
// lies over the photo's edge, in light and in dark alike, as A draws it:
// no colour token is the ink in dark.
const WIDTH: Record<Size, string> = {
  top: 'w-portrait-top',
  settings: 'w-portrait-opening',
  opening: 'w-portrait-opening',
  names: 'w-portrait-names',
  dialog: 'w-portrait-names',
  request: 'w-portrait-message',
}

const props = defineProps<{
  name: string
  // One of six sizes: ConversationTop, Settings, the conversation's
  // opening, the first start (NamesForm), the agent's dialog
  // (AgentDialog), and beside the agent's description in a permission
  // request.
  size: Size
  // The photo version, or null for no photo. When omitted, the version
  // the names carry.
  photo?: string | null
}>()

const version = computed(() => (props.photo !== undefined ? props.photo : (store.state.names?.photo ?? null)))
const photoSrc = computed(() => (version.value && version.value !== store.photoFailure.version ? photoPath(version.value) : null))
// Notes the version the photo asked for, since its failure may come once
// another has been set, or none.
function loadFailed(event: Event) {
  const { version: asked } = (event.currentTarget as HTMLElement).dataset
  if (asked) store.photoFailed(asked)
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
  <span
    data-testid="agent-portrait"
    :data-size="size"
    class="@container relative inline-block shrink-0 aspect-portrait overflow-hidden rounded-portrait after:pointer-events-none after:absolute after:inset-0 after:rounded-portrait after:inset-ring after:inset-ring-[rgb(20_27_24/0.08)]"
    :class="WIDTH[size]"
    aria-hidden="true"
  >
    <span data-testid="portrait-fallback" class="absolute inset-0 grid place-items-center bg-niche-bottom bg-linear-to-b from-niche-top to-niche-bottom font-heading text-[42cqw] leading-none font-medium text-niche-foreground"
      ><span data-testid="portrait-initial">{{ initial }}</span></span
    >
    <img v-if="photoSrc" :key="photoSrc" data-testid="portrait-photo" class="absolute inset-0 size-full object-cover" :src="photoSrc" :data-version="version" alt="" decoding="async" @error="loadFailed" />
  </span>
</template>
