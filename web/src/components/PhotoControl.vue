<script setup lang="ts">
// PhotoControl: chooses, changes or removes the agent's photo, at the
// first start under the portrait and in Settings under the agent's name.
// A chosen picture is prepared here on a canvas, as lib/photo.ts says, and
// only the prepared JPEG is sent: the chosen file never leaves the device.
// Each control is its own button, named by its text and reachable by
// keyboard; the file input is never in the way. The outcome is announced
// to screen readers, and a failure is shown in its own sentence. A change
// goes to store.photoChanged(), and every portrait then shows it.
import { computed, nextTick, ref } from 'vue'
import { store } from '../app'
import type { Refusal, Unreachable } from '../lib/api'
import { preparePhoto, removePhoto, sendPhoto } from '../lib/photo'
import { W } from '../lib/words'

// `agent`: the agent's name, for the hint. `place`: where the control is.
// `photo`: the stored photo's version, or null for none.
const props = defineProps<{ agent: string; place: 'names' | 'settings'; photo: string | null }>()

const has = computed(() => Boolean(props.photo))
const busy = ref<'setting' | 'removing' | null>(null)
const sentence = ref<string | null>(null)
const said = ref('')
const field = ref<HTMLInputElement | null>(null)
const chooser = ref<HTMLButtonElement | null>(null)

function failure(result: Refusal | Unreachable): string {
  if (result.kind === 'unreachable') return W.photo.unreachable
  if (['too_large', 'not_a_photo', 'photo_unreadable', 'too_many_pixels'].includes(result.error)) return W.photo.refused
  return W.photo.failed
}

function choose() {
  if (busy.value) return
  sentence.value = null
  field.value?.click()
}

async function chosen() {
  const given = field.value?.files?.[0] ?? null
  if (field.value) field.value.value = ''
  if (!given || busy.value) return
  busy.value = 'setting'
  sentence.value = null
  said.value = ''
  try {
    let prepared: Blob
    try {
      prepared = await preparePhoto(given)
    } catch {
      sentence.value = W.photo.unreadable
      return
    }
    const result = await sendPhoto((input, init) => fetch(input, init), prepared)
    if (result.ok) {
      store.photoChanged(result.data.photo)
      said.value = W.photo.set
    } else {
      sentence.value = failure(result)
    }
  } finally {
    busy.value = null
  }
}

async function remove() {
  if (busy.value) return
  busy.value = 'removing'
  sentence.value = null
  said.value = ''
  try {
    const result = await removePhoto((input, init) => fetch(input, init))
    if (result.ok) {
      store.photoChanged(null)
      said.value = W.photo.removed
      // The Remove button is gone, so move the focus to the button that
      // chooses a photo.
      await nextTick()
      chooser.value?.focus({ preventScroll: true })
    } else {
      sentence.value = failure(result)
    }
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div data-testid="photo-control" class="photo-control" :class="`photo-${props.place}`">
    <input ref="field" class="visually-hidden" type="file" accept="image/*" tabindex="-1" aria-hidden="true" @change="chosen" />
    <div data-testid="photo-buttons" class="photo-buttons">
      <button
        ref="chooser"
        data-testid="photo-choose"
        :data-variant="props.place === 'settings' ? 'ghost' : 'outline'"
        class="button photo-choose"
        :class="{ quiet: props.place === 'settings' }"
        type="button"
        :aria-busy="busy === 'setting' ? 'true' : undefined"
        @click="choose"
      >
        {{ busy === 'setting' ? W.photo.setting : has ? W.photo.change : W.photo.choose }}
      </button>
      <button
        v-if="has"
        data-testid="photo-remove"
        :data-variant="props.place === 'settings' ? 'ghost' : 'outline'"
        class="button photo-remove"
        :class="{ quiet: props.place === 'settings' }"
        type="button"
        :aria-busy="busy === 'removing' ? 'true' : undefined"
        @click="remove"
      >
        {{ busy === 'removing' ? W.photo.removing : W.photo.remove }}
      </button>
    </div>
    <p v-if="props.place === 'names' && !has" data-testid="names-hint" class="names-hint">{{ W.photo.hint(props.agent) }}</p>
    <p v-if="sentence" class="form-error" role="alert">{{ sentence }}</p>
    <p class="visually-hidden" role="status">{{ said }}</p>
  </div>
</template>
