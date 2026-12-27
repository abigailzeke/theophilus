<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockItem } from '.'
import { computed } from 'vue'
import { Item, ItemContent, ItemDescription, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'
import { BLOCK_TONES, firstLines, UNDER } from '.'
import BlockRows from './BlockRows.vue'

// A list, each item a row the card's width, split by hairlines: its title,
// and under it its note and its facts, where it has them. The rows lead
// nowhere, and stand where a row that does would. An item's picture stands
// small at its row's start, and so does the mark of how it stands, whose
// words are in its facts; where any row has a mark, one with none keeps its
// room, so that their titles start on one line. A long list may be shown in
// part, by `most` and `rest` (BlockRows.vue). An item has nothing it is known by
// but its place.
// `short` is for a place that shows a few at a glance, in rows of one height:
// an item's title in as many lines as its row has room for, and under it one
// line alone, its note, or its facts where it has none; and facts that a note
// stands in place of are heard still.
const props = defineProps<{
  items: readonly BlockItem[]
  most?: number
  rest?: string
  short?: boolean
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ more: [] }>()

// Whether any of the rows shown has a mark.
const isMarked = computed(() => props.items.slice(0, props.most).some(({ tone }) => tone))
</script>

<template>
  <BlockRows
    v-slot="{ item }"
    data-slot="block-list"
    :items="items"
    :key-of="(_, index) => index"
    :most="most"
    :rest="rest"
    :short="short"
    :class="props.class"
    @more="emit('more')"
  >
    <Item class="relative py-0">
      <ItemLink as="div" :class="!short && 'py-3'">
        <Picture v-if="item.picture" :src="item.picture" :of="items" :class="['shrink-0 rounded-sm', short ? 'size-[min(--spacing(10),100cqh)]' : 'size-10']" />
        <component :is="BLOCK_TONES[item.tone].icon" v-if="item.tone" data-slot="block-tone" aria-hidden="true" class="size-icon-sm shrink-0" :class="[BLOCK_TONES[item.tone].ink, !short && 'mt-0.5 self-start']" />
        <span v-else-if="isMarked" class="w-icon-sm shrink-0" />
        <ItemContent :class="short ? 'gap-0' : 'gap-0.5'">
          <ItemTitle :class="['text-control', short && 'w-full']">
            <bdi :class="short && firstLines(Boolean(item.note || item.facts))">{{ item.title }}</bdi>
          </ItemTitle>
          <ItemText v-if="item.note" :class="['flex-none', short && ['w-full truncate text-muted-foreground', UNDER]]">
            <bdi>{{ item.note }}</bdi>
          </ItemText>
          <ItemDescription v-if="item.facts" :class="['tabular-nums', short && (item.note ? 'sr-only' : ['w-full truncate', UNDER])]">
            <bdi>{{ item.facts }}</bdi>
          </ItemDescription>
        </ItemContent>
      </ItemLink>
    </Item>
  </BlockRows>
</template>
