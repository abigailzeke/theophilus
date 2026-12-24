<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockItem } from '.'
import { Item, ItemContent, ItemDescription, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'
import { BLOCK_TONES } from '.'
import BlockRows from './BlockRows.vue'

// A list, each item a row the card's width, split by hairlines: its title,
// and under it its note and its facts, where it has them. The rows lead
// nowhere, and stand where a row that does would. An item's picture stands
// small at its row's start, and so does the mark of how it stands, whose
// words are in its facts. A long list may be shown in part, by `most` and
// `rest` (BlockRows.vue). An item has nothing it is known by but its place.
const props = defineProps<{
  items: readonly BlockItem[]
  most?: number
  rest?: string
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ more: [] }>()
</script>

<template>
  <BlockRows
    v-slot="{ item }"
    data-slot="block-list"
    :items="items"
    :key-of="(_, index) => index"
    :most="most"
    :rest="rest"
    :class="props.class"
    @more="emit('more')"
  >
    <Item class="py-0">
      <ItemLink as="div" class="py-3">
        <Picture v-if="item.picture" :src="item.picture" :of="items" class="size-10 shrink-0 rounded-sm" />
        <component :is="BLOCK_TONES[item.tone].icon" v-if="item.tone" data-slot="block-tone" aria-hidden="true" class="mt-0.5 size-icon-sm shrink-0 self-start" :class="BLOCK_TONES[item.tone].ink" />
        <ItemContent class="gap-0.5">
          <ItemTitle class="text-control">
            <bdi>{{ item.title }}</bdi>
          </ItemTitle>
          <ItemText v-if="item.note" class="flex-none">
            <bdi>{{ item.note }}</bdi>
          </ItemText>
          <ItemDescription v-if="item.facts" class="tabular-nums">
            <bdi>{{ item.facts }}</bdi>
          </ItemDescription>
        </ItemContent>
      </ItemLink>
    </Item>
  </BlockRows>
</template>
