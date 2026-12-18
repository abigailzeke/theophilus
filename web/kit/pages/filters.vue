<script setup lang="ts">
// The kit's parts that narrow a list, as the log draws them: the checkbox
// in the row that is its target, and the chip of a choice in force with the
// control that takes it away. Each under a heading of its name, each state
// in an element named kit-<part>-<state>. Its words are placeholders.
// e2e/kit/filters.mjs drives it.
import { ref } from 'vue'
import { Checkbox } from '@/components/ui/checkbox'
import { Chip, ChipRemove } from '@/components/ui/chip'

const unchecked = ref(false)
const checked = ref(true)
const chips = ref(['A choice', 'Another'])
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">checkbox</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-checkbox-unchecked" class="flex flex-col gap-2 p-2">
          <label class="flex min-h-target cursor-pointer items-center gap-3">
            <Checkbox v-model="unchecked" />
            <span>A choice</span>
          </label>
          <p class="text-xs text-muted-foreground">unchecked</p>
        </div>
        <div data-testid="kit-checkbox-checked" class="flex flex-col gap-2 p-2">
          <label class="flex min-h-target cursor-pointer items-center gap-3">
            <Checkbox v-model="checked" />
            <span>Another choice</span>
          </label>
          <p class="text-xs text-muted-foreground">checked</p>
        </div>
        <div data-testid="kit-checkbox-held" class="flex flex-col gap-2 p-2">
          <label class="flex min-h-target items-center gap-3">
            <Checkbox :model-value="true" disabled />
            <span>A held choice</span>
          </label>
          <p class="text-xs text-muted-foreground">held, checked</p>
        </div>
        <div data-testid="kit-checkbox-held-unchecked" class="flex flex-col gap-2 p-2">
          <label class="flex min-h-target items-center gap-3">
            <Checkbox :model-value="false" disabled />
            <span>Another held choice</span>
          </label>
          <p class="text-xs text-muted-foreground">held, unchecked</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">chip</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-chip-rest" class="flex flex-col gap-2 p-2">
          <ul class="flex flex-wrap gap-2" aria-label="Choices in force">
            <Chip v-for="chip in chips" :key="chip" as="li">
              {{ chip }}
              <ChipRemove :aria-label="`Remove ${chip}`" @click="chips = chips.filter((each) => each !== chip)" />
            </Chip>
          </ul>
          <p class="text-xs text-muted-foreground">two chips, each taken away by its own control</p>
        </div>
        <div data-testid="kit-chip-long" class="flex flex-col gap-2 p-2">
          <ul class="flex flex-wrap gap-2" aria-label="A long choice in force">
            <Chip as="li">
              A choice whose words run on past the width of a phone's window, and wrap
              <ChipRemove aria-label="Remove a long choice" />
            </Chip>
          </ul>
          <p class="text-xs text-muted-foreground">long words, wrapped inside the pill</p>
        </div>
      </div>
    </section>
  </div>
</template>
