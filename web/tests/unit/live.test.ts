// The App kept live by the stream of notices (lib/live.ts, and the store's
// use of it): what each notice reads again, and only once; which notice may
// wait to be read, and how long; what waits while this device holds a stream
// of its own; the opening's catch up; and the stream opened again, with a wait
// that grows.

import { describe, expect, it } from 'vitest'
import type { Api, NoticeHandlers, NoticesOutcome } from '../../src/lib/api'
import { buildEntries } from '../../src/lib/conversation'
import { plain } from '../../src/lib/grants'
import { sentenceOf } from '../../src/lib/log'
import { AFTER_OWN, GATHER, LIVED, MAY_WAIT, OWN, READS_FOR, createLive, type Read } from '../../src/lib/live'
import { STREAM_SILENCE } from '../../src/lib/store'
import { WAITS } from '../../src/lib/waits'
import { device } from './device'
import { fake, request, settle } from './fake'
import { named } from './named'

const user = (id: string, text = 'Plan Florence.') => ({ id, sender: 'user' as const, text, time: '2026-12-12T21:00:00.000+08:00' })
const agent = (text = 'Five days, then.') => ({ id: null, sender: 'agent' as const, text, time: '2026-12-12T21:00:05.000+08:00' })

async function opened() {
  const one = device()
  await one.store.start()
  await settle()
  one.open()
  one.advance(GATHER)
  await settle()
  return one
}

describe('a notice', () => {
  it.each(['reply_ended', 'outputs'])('raises at %s the count at which the Files view reads its list again', async (kind) => {
    const one = await opened()
    const before = one.store.state.outputsNoticed
    one.announce(kind)
    one.advance(GATHER)
    await settle()
    expect({ raised: one.store.state.outputsNoticed - before, reads: READS_FOR[kind].includes('outputs') }).toEqual({ raised: 1, reads: true })
  })

  it('of the work queue has the dashboard read again, and nothing else', async () => {
    const one = await opened()
    const before = { ...one.calls }
    const noticed = one.store.state.dashboardNoticed
    one.announce('queue')
    one.advance(GATHER)
    await settle()
    expect([one.calls, one.store.state.dashboardNoticed]).toEqual([before, noticed + 1])
  })

  it.each(['panels', 'settings', 'servers', 'session', 'memory', 'reply_ended', 'outputs', 'queue'])('raises at %s the count at which the dashboard, while it is held, is read again', async (kind) => {
    const one = await opened()
    const before = one.store.state.dashboardNoticed
    one.announce(kind)
    one.advance(GATHER)
    await settle()
    expect({ raised: one.store.state.dashboardNoticed - before, reads: READS_FOR[kind].includes('dashboard') }).toEqual({ raised: 1, reads: true })
  })

  it('reads again what its kind touches, once for the notices that come together', async () => {
    const one = await opened()
    const before = { ...one.calls }
    one.world.messages = { session: 's1', messages: [user('m-1')], answering: 'm-1' }
    one.announce('message')
    one.announce('reply_begun')
    await settle()
    expect(one.calls.messages).toBe(before.messages)
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(before.messages + 1)
    expect(one.store.state.answering).toBe('m-1')
    one.announce('permission')
    one.announce('session')
    one.advance(GATHER)
    await settle()
    expect(one.calls.permissions).toBe(before.permissions + 1)
    expect(one.calls.messages).toBe(before.messages + 2)
    expect(one.calls.unsaved).toBe(before.unsaved + 1)
  })

  it('is not read for again when a read already holds it', async () => {
    const one = await opened()
    const before = one.calls.messages
    one.announce('message')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(before + 1)
    // Heard late, after a read that holds it.
    one.stream().handlers.notice?.(one.server.number, 'reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(before + 1)
  })

  it('heard while a read is out is read for once more, after it', async () => {
    const one = await opened()
    let open: () => void = () => {}
    one.world.messagesGate = new Promise((resolve) => (open = resolve))
    const before = one.calls.messages
    one.announce('message')
    one.advance(GATHER)
    await settle()
    one.announce('message')
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(before + 1)
    one.world.messagesGate = null
    open()
    await settle()
    expect(one.calls.messages).toBe(before + 2)
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(before + 2)
  })

  it('of the settings is counted, for Settings to read them again; of the memory reads the unsaved sessions', async () => {
    const one = await opened()
    const before = { ...one.calls, settings: one.store.state.settingsNoticed }
    one.announce('settings')
    one.announce('memory')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.settingsNoticed).toBe(before.settings + 1)
    expect(one.calls.unsaved).toBe(before.unsaved + 1)
    // No session shown is being taken into the memory: the messages wait.
    expect(one.calls.messages).toBe(before.messages)
  })

  it('of the settings brings the pause between messages, turned off on another device', async () => {
    const one = await opened()
    one.store.pacedChanged(true)
    one.api.names = async () => ({ ok: true, data: named({ paced_bubbles: false }), notice: one.server.number })
    one.announce('settings')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.names?.paced_bubbles).toBe(false)
  })

  it('of the names takes the first start on to the conversation, once confirmed elsewhere', async () => {
    const one = device()
    let confirmed = false
    one.api.names = async () => ({ ok: true, data: named({ confirmed, agent: 'Lark', user: confirmed ? 'Ana' : null }), notice: one.server.number })
    await one.store.start()
    await settle()
    one.open()
    expect(one.store.state.phase).toBe('names')
    confirmed = true
    const before = one.calls.messages
    one.announce('names')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.phase).toBe('ready')
    expect(one.store.state.names?.user).toBe('Ana')
    expect(one.calls.messages).toBe(before + 1)
  })
})

// When the dashboard is read again over the milliseconds given, a hundredth of
// a second at a time, `at` called at each with the time since the first.
function readOver(one: Awaited<ReturnType<typeof opened>>, milliseconds: number, at: (time: number) => void): number[] {
  const times: number[] = []
  for (let time = 0; time < milliseconds; time += 10) {
    at(time)
    const before = one.store.state.dashboardNoticed
    one.advance(10)
    if (one.store.state.dashboardNoticed > before) times.push(time + 10)
  }
  return times
}

// The connection lost, `meanwhile` called as it is, until a stream is open again
// after three seconds: how many times the dashboard is read over those.
async function lose(one: Awaited<ReturnType<typeof opened>>, meanwhile = () => {}): Promise<number> {
  const before = one.store.state.dashboardNoticed
  one.stream().end()
  meanwhile()
  await settle()
  one.advance(3000)
  await settle()
  const lost = one.store.state.dashboardNoticed - before
  one.open()
  return lost
}

// A notice of the subagents where the connection is lost 300 ms after it: how
// many times the dashboard is read while it is lost, and when over the second
// after a stream is open again, nothing having changed since.
async function readAsLost(one: Awaited<ReturnType<typeof opened>>, meanwhile = () => {}): Promise<{ lost: number; again: number[] }> {
  one.announce('subagents')
  one.advance(300)
  return { lost: await lose(one, meanwhile), again: readOver(one, 1000, () => {}) }
}

// This device's own reply, held until the function that this gives is called.
async function replying(one: Awaited<ReturnType<typeof opened>>): Promise<() => void> {
  let end = () => {}
  one.world.steps.push(async (_id, _text, handlers) => {
    handlers.notice?.(one.server.number)
    await new Promise<void>((resolve) => (end = resolve))
    return { kind: 'reply', text: 'Each of them is back.', contextTokens: 1, contextWindow: 2 }
  })
  one.store.send('Count the steps, and list the ferries.')
  await settle()
  return () => end()
}

describe('a notice of the subagents, which may wait a second', () => {
  it('has the dashboard read again within its second, and once', async () => {
    const one = await opened()
    const before = { ...one.calls }
    expect(readOver(one, 4000, (time) => time === 0 && one.announce('subagents'))).toEqual([1000])
    expect([MAY_WAIT, READS_FOR.subagents, one.calls]).toEqual([{ subagents: 1000 }, ['dashboard'], before])
  })

  it('is read for no more than once a second, forty of them in ten seconds, and the last of them always', async () => {
    const one = await opened()
    const times = readOver(one, 13000, (time) => time < 10000 && time % 250 === 0 && one.announce('subagents'))
    const gaps = times.slice(1).map((time, at) => time - times[at])
    // As they come, and not only once they have ended.
    expect([times.length >= 9, times.length <= 11, Math.min(...gaps) >= 1000, times.at(-1)! > 9750]).toEqual([true, true, true, true])
  })

  it('is read with one that may not wait, which is read when it would be without it', async () => {
    const one = await opened()
    const during = readOver(one, 13000, (time) => {
      if (time < 10000 && time % 250 === 0) one.announce('subagents')
      if (time === 4600) one.announce('queue')
    })
    expect(during.filter((time) => time > 4600)[0]).toBe(4600 + GATHER)
    // It takes with it those before it and those heard as it is gathered, and
    // the next of them has a second of its own.
    const heard = { 0: 'subagents', 500: 'queue', 520: 'subagents', 700: 'subagents' } as Record<number, string>
    expect(readOver(one, 4000, (time) => heard[time] && one.announce(heard[time]))).toEqual([500 + GATHER, 1700])
    expect(readOver(one, 4000, (time) => time < 530 && heard[time] && one.announce(heard[time]))).toEqual([500 + GATHER])
  })

  it('is not hurried by one that asks for something else', async () => {
    const one = await opened()
    const heard = { 0: 'subagents', 100: 'names' } as Record<number, string>
    expect(readOver(one, 3000, (time) => heard[time] && one.announce(heard[time]))).toEqual([1000])
  })

  it('leaves what another notice asks for to be gathered as ever', async () => {
    const one = await opened()
    const before = one.calls.messages
    const heard = { 0: 'subagents', 980: 'message', 1010: 'message' } as Record<number, string>
    expect(readOver(one, 3000, (time) => heard[time] && one.announce(heard[time]))).toEqual([1000])
    await settle()
    expect(one.calls.messages).toBe(before + 1)
  })

  it('has it read while this device holds its own reply, and nothing of the conversation', async () => {
    const one = await opened()
    let end = () => {}
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      one.announce('message')
      one.announce('subagents')
      await new Promise<void>((resolve) => (end = resolve))
      return { kind: 'reply', text: 'Each of them is back.', contextTokens: 1, contextWindow: 2 }
    })
    const read = one.calls.messages
    one.store.send('Count the steps, and list the ferries.')
    await settle()
    const during = [readOver(one, 1000, () => {}), one.calls.messages - read]
    end()
    await settle()
    expect(during).toEqual([[1000], 0])
  })

  it('that waits as the connection is lost is read once the stream is open again, and not before', async () => {
    const one = await opened()
    expect(await readAsLost(one)).toEqual({ lost: 0, again: [GATHER] })
    // And the next has a second of its own.
    expect(readOver(one, 3000, (time) => time === 0 && one.announce('subagents'))).toEqual([1000])
  })

  it('that waits as the connection is lost is read as soon while this device holds its own reply', async () => {
    const one = await opened()
    const read = one.calls.messages
    const end = await replying(one)
    const during = [await readAsLost(one), one.calls.messages - read]
    end()
    await settle()
    expect(during).toEqual([{ lost: 0, again: [GATHER] }, 0])
  })

  it('that waits as the connection is lost is read once the stream is open again, whatever was read of it meanwhile', async () => {
    const one = await opened()
    const end = await replying(one)
    // Heard while the reply was held, and read for as that ends.
    const meanwhile = () => {
      one.stream().handlers.notice?.((one.server.number += 1), 'memory')
      end()
    }
    expect(await readAsLost(one, meanwhile)).toEqual({ lost: 1, again: [GATHER] })
  })

  it('that waits is read though the connection is lost again before that, just as a stream has opened', async () => {
    const one = await opened()
    one.announce('subagents')
    one.advance(300)
    await lose(one)
    one.advance(20)
    await lose(one)
    expect([one.streams.length, readOver(one, 1000, () => {})]).toEqual([3, [GATHER]])
  })

  it('whose second is over while a stream is asked for and not open yet waits until it is', async () => {
    const one = await opened()
    one.announce('subagents')
    one.advance(300)
    one.stream().end()
    await settle()
    // Asked for at once, as the App wakes.
    await one.store.wake()
    await settle()
    const asked = [one.streams.length, readOver(one, 2000, () => {})]
    one.open()
    expect([...asked, readOver(one, 1000, () => {})]).toEqual([2, [], [GATHER]])
  })

  it('that waits as the server starts again, with lower numbers, hides none that comes after', async () => {
    const one = await opened()
    one.server.number = 1000
    one.announce('subagents')
    one.server.number = 2
    one.stream().end()
    await settle()
    // Opened again at once, while that notice waits still.
    await one.store.wake()
    await settle()
    expect(one.streams.length).toBe(2)
    one.open()
    expect(readOver(one, 1000, () => {})).toEqual([GATHER])
    expect(readOver(one, 1000, (time) => time === 0 && one.announce('queue'))).toEqual([GATHER])
  })
})

describe('a notice of the names', () => {
  it('shows a photo changed on another device, and never puts back an older one over this device’s change', async () => {
    const one = await opened()
    let photo: string | null = 'v2'
    one.api.names = async () => ({ ok: true, data: named({ agent: 'Lark', user: 'Ana', photo }), notice: one.server.number })
    one.announce('names')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.names?.photo).toBe('v2')
    let open: () => void = () => {}
    const gate = new Promise<void>((resolve) => (open = resolve))
    one.api.names = async () => {
      const said = { ok: true as const, data: named({ agent: 'Lark', user: 'Ana', photo }), notice: one.server.number }
      await gate
      return said
    }
    photo = 'v3'
    one.announce('names')
    one.advance(GATHER)
    await settle()
    one.store.photoChanged('v4')
    open()
    await settle()
    expect(one.store.state.names?.photo).toBe('v4')
  })
})

describe('the stream', () => {
  it('is not asked for until a read has said a notice’s number', async () => {
    const one = fake()
    let asked = 0
    one.api.notices = async () => {
      asked += 1
      return { kind: 'ended' }
    }
    await one.store.start()
    await settle()
    await one.store.wake()
    await settle()
    one.advance(120000)
    await settle()
    expect(asked).toBe(0)
  })

  it('opened reads again only what no read is known to hold', async () => {
    const one = device()
    await one.store.start()
    await settle()
    const read = { ...one.calls }
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.calls).toEqual(read)
    // Opened again after something changed while it was closed.
    one.server.number += 3
    one.stream().end()
    await settle()
    one.advance(WAITS[0])
    await settle()
    expect(one.streams.length).toBe(2)
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read.messages + 1)
    expect(one.calls.permissions).toBe(read.permissions + 1)
    expect(one.calls.unsaved).toBe(read.unsaved + 1)
  })

  it('opened on a server started again, whose numbers are lower, reads everything again', async () => {
    const one = await opened()
    one.server.number = 1000
    one.announce('message')
    one.advance(GATHER)
    await settle()
    const read = { ...one.calls }
    one.server.number = 2
    one.stream().end()
    await settle()
    one.advance(WAITS[0])
    await settle()
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read.messages + 1)
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read.messages + 2)
  })

  it('is said to have opened each time it does, once: with the number it had, on a server started again, and while this device holds a stream of its own', async () => {
    const one = device()
    await one.store.start()
    await settle()
    const seen = [one.store.state.noticesOpened]
    const open = async () => {
      one.open()
      one.advance(GATHER)
      await settle()
      seen.push(one.store.state.noticesOpened)
    }
    const openAgain = async () => {
      one.stream().end()
      await settle()
      one.advance(WAITS.at(-1)!)
      await settle()
      await open()
    }
    await open()
    await openAgain()
    one.server.number = 1000
    one.announce('message')
    one.server.number = 2
    await openAgain()
    await new Promise<void>((ends) => {
      one.world.steps.push(async () => {
        await openAgain()
        ends()
        return { kind: 'reply', text: 'Five days, then.', contextTokens: 1, contextWindow: 2 }
      })
      one.store.send('Plan.')
    })
    // What waited for it to end is read now, the opening among it.
    await settle()
    one.advance(GATHER)
    await settle()
    expect([...seen, one.store.state.noticesOpened]).toEqual([0, 1, 2, 3, 4, 4])
  })

  it('that ends is opened again after a wait that grows to half a minute, and begins again once one stays open', async () => {
    const one = await opened()
    const waited: number[] = []
    for (let tries = 0; tries < 8; tries += 1) {
      const count = one.streams.length
      one.stream().end()
      await settle()
      let gap = 0
      while (one.streams.length === count) {
        one.advance(500)
        gap += 500
        await settle()
      }
      waited.push(gap)
    }
    expect(waited).toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000])
    one.open()
    one.advance(LIVED)
    one.stream().end()
    await settle()
    const count = one.streams.length
    one.advance(WAITS[0])
    await settle()
    expect(one.streams.length).toBe(count + 1)
  })

  it('is opened again at once when the App wakes and it is not alive, and the App reads once', async () => {
    const one = await opened()
    // Alive: the App reads again, as it always did, and keeps its stream.
    const read = one.calls.messages
    await one.store.wake()
    await settle()
    expect(one.streams.length).toBe(1)
    expect(one.calls.messages).toBe(read + 1)
    // Silent past STREAM_SILENCE, as a phone's page stopped in the
    // background: opened again at once, and the reading the wake made
    // holds what the opening would read.
    one.advance(STREAM_SILENCE + 1)
    await one.store.wake()
    await settle()
    expect(one.streams[0].aborted).toBe(true)
    expect(one.streams.length).toBe(2)
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read + 2)
  })

  it('silent for too long is stopped as broken, and opened again', async () => {
    const one = await opened()
    one.advance(STREAM_SILENCE + 1)
    one.store.checkStream()
    await settle()
    expect(one.streams[0].aborted).toBe(true)
    one.advance(WAITS[0])
    await settle()
    expect(one.streams.length).toBe(2)
  })
})

describe('the device that sent the message', () => {
  it('passes over the notices of its own turn, reading the usage once and nothing more than it did', async () => {
    const one = await opened()
    const read = { ...one.calls }
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      handlers.started?.()
      one.announce('message')
      one.announce('reply_begun')
      handlers.text?.('Five days')
      one.announce('permission')
      one.announce('permission')
      one.announce('message')
      return { kind: 'reply', text: 'Five days, then.', contextTokens: 900, contextWindow: 200000 }
    })
    one.store.send('Plan Florence.')
    await settle()
    // Its reply_ended, heard after its stream ended.
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls).toEqual({ ...read, permissions: read.permissions + 1, unsaved: read.unsaved + 1, usage: read.usage + 1 })
    // A later turn, another device's, is read for.
    one.announce('message')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read.messages + 1)
  })

  it('reads what another device did before its turn, heard while its own stream was held', async () => {
    const one = await opened()
    const read = one.calls.messages
    one.world.steps.push(async (_id, _text, handlers) => {
      // Another device's turn, heard late, then this one's.
      one.announce('message')
      one.announce('reply_ended')
      handlers.notice?.(one.server.number)
      one.announce('reply_begun')
      one.announce('message')
      one.announce('reply_ended')
      return { kind: 'reply', text: 'Done.', contextTokens: 1, contextWindow: 2 }
    })
    one.store.send('Plan.')
    await settle()
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read + 1)
  })

  it('whose stream broke reads what it held, as any other device', async () => {
    const one = await opened()
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      one.announce('message')
      return { kind: 'broken' }
    })
    const read = one.calls.messages
    one.store.send('Plan.')
    await settle()
    one.advance(GATHER)
    await settle()
    // The refresh after a broken stream reads once, and holds the notice.
    expect(one.calls.messages).toBe(read + 1)
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read + 2)
  })

  it('has the dashboard read again while its own reply is still being written, where the agent adds to the work queue', async () => {
    const one = await opened()
    let end = () => {}
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      one.announce('message')
      one.announce('queue')
      await new Promise<void>((resolve) => (end = resolve))
      return { kind: 'reply', text: 'It waits in the queue.', contextTokens: 1, contextWindow: 2 }
    })
    const [noticed, read] = [one.store.state.dashboardNoticed, one.calls.messages]
    one.store.send('Which night suits?')
    await settle()
    one.advance(GATHER)
    await settle()
    const during = [one.store.state.dashboardNoticed - noticed, one.calls.messages - read]
    end()
    await settle()
    expect(during).toEqual([1, 0])
    // And once more after its end, for what else the reply changed.
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.dashboardNoticed - noticed).toBe(2)
  })

  it('still reads for its own turn the usage, the files under outputs/ and the dashboard alone, which no stream shows', () => {
    expect([...AFTER_OWN]).toEqual(['usage', 'outputs', 'dashboard'])
  })

  // Each kind of its own turn's notices, asking for every read, or for the
  // reads READS_FOR gives it: the reads made are those of AFTER_OWN alone.
  it.each([...OWN].flatMap((kind) => [
    [kind, 'every read', EVERY],
    [kind, 'its own reads', READS_FOR[kind]],
  ] as const))('makes for its own %s, asking for %s, the reads of AFTER_OWN and no other', (kind, _asking, reads) => {
    const given = READS_FOR[kind]
    READS_FOR[kind] = reads
    try {
      expect(readsOnItsOwnTurn(kind)).toEqual(reads.filter((read) => AFTER_OWN.has(read)))
    } finally {
      READS_FOR[kind] = given
    }
  })
})

// Every read a notice may ask for.
const EVERY: readonly Read[] = ['messages', 'permissions', 'unsaved', 'names', 'settings', 'plaques', 'updates', 'models', 'usage', 'outputs', 'dashboard']

// The reads the notices module asks for when a device that holds its own
// stream hears a notice of kind from its turn, and the stream then ends
// whole. Every read is first known to hold the notices before the turn.
function readsOnItsOwnTurn(kind: string): Read[] {
  const asked: Read[] = []
  const later: Array<() => void> = []
  let stream: NoticeHandlers = {}
  const live = createLive({
    api: {
      notices: (handlers: NoticeHandlers) => {
        stream = handlers
        return new Promise<NoticesOutcome>(() => {})
      },
    } as unknown as Api,
    now: () => 0,
    later: (_milliseconds, call) => {
      later.push(call)
      return () => {}
    },
    read: (read) => {
      asked.push(read)
      return false
    },
    opened: () => {},
    silence: STREAM_SILENCE,
  })
  for (const read of EVERY) live.ended(read, live.began(read), 'shown', 0)
  stream.open?.(0)
  live.hold()
  stream.notice?.(1, kind)
  live.release(0)
  for (const call of later.splice(0)) call()
  return asked
}

describe('a reply on its way, as another device shows it', () => {
  it('stands under the message being answered, with no word yet, as the sender shows it', () => {
    const entries = buildEntries([user('m-1')], [], [], null, 'm-1')
    expect(entries.map((entry) => entry.type)).toEqual(['user', 'agent'])
    const reply = entries[1]
    expect(reply.type === 'agent' && reply.streaming && reply.text === '' && !reply.empty).toBe(true)
  })

  it('goes once the reply is held, and is never drawn twice beside the reply this device streams', () => {
    expect(buildEntries([user('m-1'), agent()], [], [], null, 'm-1').map((entry) => entry.type)).toEqual(['user', 'agent'])
    expect(buildEntries([user('m-1')], [], [], null, null).map((entry) => entry.type)).toEqual(['user'])
    expect(buildEntries([user('m-1')], [], [], null, 'm-9').map((entry) => entry.type)).toEqual(['user'])
    const mine = { key: 'm1', id: 'm-1', text: 'Plan Florence.', status: 'streaming' as const, reply: 'Five', failure: null, afterWrapUp: false, waits: 0 }
    const drawn = buildEntries([user('m-1')], [mine], [], null, 'm-1')
    expect(drawn.filter((entry) => entry.type === 'agent').length).toBe(1)
    const broken = { ...mine, status: 'failed' as const, reply: '' }
    expect(buildEntries([user('m-1')], [broken], [], null, 'm-1').filter((entry) => entry.type === 'agent').length).toBe(1)
  })

  it('is said by the reading of the messages, and gone at the next', async () => {
    const one = await opened()
    one.world.messages = { session: 's1', messages: [user('m-1')], answering: 'm-1' }
    one.announce('message')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.answering).toBe('m-1')
    one.world.messages = { session: 's1', messages: [agent(), user('m-1')], answering: null }
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.answering).toBe(null)
  })

  it('a permission request raised on another device appears here, and leaves once answered there', async () => {
    const one = await opened()
    one.world.permissions = [request('r1')]
    one.announce('permission')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.requests.map((shown) => shown.request.id)).toEqual(['r1'])
    one.world.permissions = []
    const read = one.calls.messages
    one.announce('permission')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.requests).toEqual([])
    expect(one.calls.messages).toBe(read + 1)
  })
})

describe('the log', () => {
  it('says an announcement of a use case in a sentence of its own', () => {
    const said = sentenceOf({
      id: 1,
      time: '2026-12-12T21:00:00.000+08:00',
      level: 'debug',
      component: 'chat_turn',
      name: 'notices.announce',
      message_id: null,
      session: null,
      task: null,
      duration_ms: 0,
      outcome: 'ok',
      repeated: 1,
      last_time: null,
      fields: [['kind', 'message']],
    })
    expect(plain(said)).toBe('Notified open Apps of a change.')
  })
})
