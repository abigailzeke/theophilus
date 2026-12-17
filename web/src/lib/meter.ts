// A share, as MeterRing and MeterBar draw it: how much of it is filled, in
// percent, and what makes it a meter of 0 to 100 named by its label, or
// null when there is no value, since a share not yet known is no meter.

import { computed, useId } from 'vue'

export interface MeterShare {
  label: string
  // The percentage read out, or null when there is none.
  value: number | null
  says: string
  // How much is filled, in percent: the value, unless given, so that a
  // share under one per cent can still draw its sliver.
  filled?: number
}

// Called in a component's setup: the id its label takes, its fill, and the
// attributes of its meter.
export function useMeter(props: MeterShare) {
  const labelId = useId()
  const fill = computed(() => props.filled ?? props.value ?? 0)
  const meter = computed(() =>
    props.value === null
      ? null
      : {
          role: 'meter',
          'aria-labelledby': labelId,
          'aria-valuemin': 0,
          'aria-valuemax': 100,
          'aria-valuenow': props.value,
          'aria-valuetext': props.says,
        },
  )
  return { labelId, fill, meter }
}
