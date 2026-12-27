// What a row says of a file under outputs/, in the Files view and in an opened
// panel of the dashboard alike: its kind and its size, why it cannot be opened,
// and, after a press that failed, that it could not be. The words themselves are
// the App's (lib/words.ts), and which of them a file is told by is decided here.

import type { AttachedFile } from './files'
import { W } from './words'

// A file's kind and its size, by its media type, which is "" where none is told.
export const factsOf = ({ media_type: type, bytes }: Pick<AttachedFile, 'media_type' | 'bytes'>): string => W.files.facts(W.files.type(type), W.files.size(bytes))

// Why a file cannot be opened here, by the server's word for it. A word that
// there is no sentence for is never drawn: it may be a stranger's.
export const refusalOf = (word: string): string => (Object.hasOwn(W.outputs.refused, word) ? W.outputs.refused[word] : W.outputs.refusedOther)

// That a file's bytes could not be read to be shared.
export const unopenedOf = (name: string): string => W.files.notOpened(name)
