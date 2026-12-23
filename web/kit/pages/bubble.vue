<script setup lang="ts">
// The kit's bubble, over the least favourable thing that can pass beneath
// it, black in light and white in dark, each state in an element named
// kit-bubble-<state>: lines of words, as wide as they are and cut to their
// place, and one control, at rest, in the warning's amber, held, and with
// words. Its words are placeholders. e2e/kit/bubble.mjs drives it.
import { ChevronLeftIcon, RotateCwIcon, SettingsIcon } from '@lucide/vue'
import { Bubble } from '@/components/ui/bubble'
import { Button } from '@/components/ui/button'
import { ShareControl } from '@/components/ui/share'

const UNDER = 'absolute inset-0 bg-[#000] dark:bg-[#fff]'
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">bubble</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-bubble-words" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Bubble>
              <span class="block text-base/5 font-semibold">A name</span>
              <span class="block text-xs">A line under it</span>
            </Bubble>
          </div>
          <p class="text-xs text-muted-foreground">words, as wide as they are</p>
        </div>
        <div data-testid="kit-bubble-words-long" class="flex flex-col gap-2 p-2">
          <div class="relative w-64 px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Bubble>
              <span class="block truncate text-base/5 font-semibold">A name of more letters than its place holds</span>
              <span class="block text-xs wrap-anywhere">A line of more words than its place holds, which wraps under itself</span>
            </Bubble>
          </div>
          <p class="text-xs text-muted-foreground">words, no wider than their place</p>
        </div>
        <div data-testid="kit-bubble-control" class="flex flex-col gap-2 p-2">
          <div class="relative flex px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Bubble holds="control">
              <Button variant="ghost" size="round" aria-label="Settings"><SettingsIcon /></Button>
            </Bubble>
            <Bubble holds="control">
              <Button variant="ghost" size="round" aria-label="Update" class="text-warning before:border-warning hover:text-warning"><RotateCwIcon /></Button>
            </Bubble>
            <Bubble holds="control">
              <Button variant="ghost" size="round" aria-label="Update, held" aria-disabled="true"><RotateCwIcon /></Button>
            </Bubble>
            <Bubble holds="control">
              <ShareControl variant="ghost" href="/kit-share.txt" opens="share" aria-label="Share notes.txt" />
            </Bubble>
          </div>
          <p class="text-xs text-muted-foreground">a round control in each: at rest, in amber, held, and the share control</p>
        </div>
        <div data-testid="kit-bubble-control-words" class="flex flex-col gap-2 p-2">
          <div class="relative flex px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Bubble holds="control">
              <Button variant="ghost" size="slim" class="gap-1 pr-3.25 pl-1.25"><ChevronLeftIcon class="size-icon" />Back</Button>
            </Bubble>
          </div>
          <p class="text-xs text-muted-foreground">a control with words</p>
        </div>
      </div>
    </section>
  </div>
</template>
