<script setup lang="ts">
// The kit's dialog: one that is as tall as what it holds, one that holds
// more than the window, and one that a press on the dimmed page closes, and
// that can be held open, each opened by a control of its own and closed at
// rest, so that a state shows the control. Behind them, a box
// that scrolls and a control, which take nothing while a dialog is open.
// Its words are placeholders. e2e/kit/dialog.mjs opens each, and drives it.
import { ref } from 'vue'
import { Button } from '@/components/ui/button'
import { Dialog, DialogBody, DialogClose, DialogHeader, DialogTitle } from '@/components/ui/dialog'

const short = ref(false)
const long = ref(false)
const light = ref(false)
const isHeld = ref(false)
const pressed = ref(0)
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">dialog</h2>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-dialog-short" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" aria-haspopup="dialog" @click="short = true">Open the short one</Button>
          <p class="text-xs text-muted-foreground">as tall as what it holds</p>
          <Dialog v-model:open="short" data-testid="dialog-short">
            <DialogHeader><DialogClose label="Close" /></DialogHeader>
            <DialogBody class="flex flex-col gap-3">
              <DialogTitle>A short dialog</DialogTitle>
              <p>A line about what it is for.</p>
              <Button variant="outline" class="self-start">A control of its own</Button>
            </DialogBody>
          </Dialog>
        </div>
        <div data-testid="kit-dialog-long" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" aria-haspopup="dialog" @click="long = true">Open the long one</Button>
          <p class="text-xs text-muted-foreground">taller than the window</p>
          <Dialog v-model:open="long" data-testid="dialog-long">
            <DialogHeader><DialogClose label="Close" /></DialogHeader>
            <DialogBody class="flex flex-col gap-3">
              <DialogTitle>A long dialog, whose title goes on until it wraps onto a second line on a phone</DialogTitle>
              <p v-for="line in 40" :key="line">Line {{ line }} of what it holds.</p>
            </DialogBody>
          </Dialog>
        </div>
        <div data-testid="kit-dialog-light" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" aria-haspopup="dialog" @click="light = true">Open the light one</Button>
          <p class="text-xs text-muted-foreground">closed by the dimmed page, and held at will</p>
          <Dialog v-model:open="light" data-testid="dialog-light" scrim-closes :held="isHeld">
            <DialogHeader><DialogClose label="Close" /></DialogHeader>
            <DialogBody class="flex flex-col gap-3">
              <DialogTitle>A light dialog</DialogTitle>
              <p data-testid="light-words">A line whose words can be selected.</p>
              <Button data-testid="light-hold" variant="outline" class="self-start" :aria-pressed="isHeld" @click="isHeld = !isHeld">{{ isHeld ? 'Let it go' : 'Hold it open' }}</Button>
            </DialogBody>
          </Dialog>
        </div>
      </div>
      <div data-testid="kit-dialog-behind" class="flex flex-col items-start gap-2 p-2">
        <div data-testid="behind-box" class="h-30 w-full overflow-y-auto border p-2" tabindex="0">
          <p v-for="line in 20" :key="line">Line {{ line }} behind.</p>
        </div>
        <Button data-testid="behind-control" variant="outline" :data-pressed="pressed" @click="pressed += 1">A control behind</Button>
      </div>
    </section>
  </div>
</template>
