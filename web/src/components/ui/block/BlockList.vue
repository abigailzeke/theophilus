<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockItem } from '.'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'

// A list, each item a row the card's width, split by the hairlines of the
// kit's list: its title, and under it its note and its facts, where it has
// them. The rows lead nowhere, and stand where a row that does would. An
// item's picture stands small at its row's start.
const props = defineProps<{
  items: readonly BlockItem[]
  class?: HTMLAttributes['class']
}>()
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
        <Picture v-if="item.picture" :src="item.picture" :of="items" class="size-10 shrink-0 rounded-sm" />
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
