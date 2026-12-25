// Every panel of a tool the App has never heard of that holds questions first, drawn:
// what is held of each is in panel-unheard.ts.

import { it } from 'vitest'
import { drawsUnheard } from './panel-unheard'

it(...drawsUnheard('questions'))
