<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockItem } from '.'
import { reactive, watch } from 'vue'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'

// A list, each item a row the card's width, split by the hairlines of the
// kit's list: its title, and under it its note and its facts, where it has
// them. The rows lead nowhere, and stand where a row that does would. An
// item's picture stands small at its row's start, for the eye alone, on a
// ground that keeps its place before it comes, and where it could not be
// loaded.
const props = defineProps<{
  items: readonly BlockItem[]
  class?: HTMLAttributes['class']
}>()

// The pictures that could not be loaded, by their addresses, each tried
// again as another list comes.
const lost = reactive(new Set<string>())
watch(() => props.items, () => lost.clear())
</script>

<template>
  <ItemGroup
    data-slot="block-list"
    :class="props.class"
  >
    <Item
      v-for="(item, index) in items"
      :key="index"
      class="py-0"
    >
      <ItemLink as="div" class="px-4 py-3">
        <span v-if="item.picture" data-slot="block-picture" aria-hidden="true" class="size-10 shrink-0 overflow-hidden rounded-sm bg-muted">
          <img v-if="!lost.has(item.picture)" :src="item.picture" alt="" decoding="async" class="size-full object-cover" @error="lost.add(item.picture)">
        </span>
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
  </ItemGroup>
</template>
