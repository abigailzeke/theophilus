import { computed, ref } from 'vue'

// A text field's words, for the kit's Input and Textarea: its caller's
// model, passed up on the native input event in the same task as the
// typing, so that a form sent at once sends them; or, given no model, the
// field's own words from its default, so that it stays a plain field.
export function useTyped(
  props: { modelValue?: string | number; defaultValue?: string | number },
  emit: (event: 'update:modelValue', value: string | number) => void,
) {
  const own = ref(props.defaultValue ?? '')
  return computed({
    get: () => (props.modelValue === undefined ? own.value : props.modelValue),
    set: (value: string | number) => {
      own.value = value
      emit('update:modelValue', value)
    },
  })
}
