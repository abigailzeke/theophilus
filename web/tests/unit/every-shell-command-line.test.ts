// The line beside the setting that allows every shell command must not
// promise more than the provider's own checks were seen to do. In the proof
// container, on Claude Code 2.1.341 started with the bare rule Bash, these
// reached the permission tool:
// a redirect, `tee -a`, `cp` and `sed -i` onto .zshrc, .bashrc, .gitconfig
// and a file under ~/.claude, outside the working directory, and
// `rm -rf` of the working directory's parent. These ran without any request:
// `python3 -c "open('/home/agent/.zshrc','a').write(...)"`,
// `sh -c 'echo ... >> /home/agent/.bashrc'`, and
// `python3 -c "import shutil; shutil.rmtree('<working directory>')"`.
// So the checks stand before a command they can read, not before every
// write to a protected file or every removal of a critical folder, and the
// line has to say so.

import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'

const line = `${W.settings.risk} ${W.settings.checks} ${W.settings.change}`

describe('the line beside the setting, against the proof', () => {
  it('does not promise that every write to a protected file still asks', () => {
    expect(line).not.toContain('before it writes to a protected file.')
    expect(line).not.toContain('before a command removes a critical folder,')
  })

  it('says that a command run through another program is not checked', () => {
    expect(line).toMatch(/do not catch every case/i)
  })
})
