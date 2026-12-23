// A message's file as the App holds one, once lib/files.ts has shaped it:
// the server's object, with the address its bytes are read from.

import type { AttachedFile } from '../../src/lib/files'

export function attached(given: Omit<AttachedFile, 'address'>): AttachedFile {
  return { ...given, address: `/api/files/${given.id}` }
}
