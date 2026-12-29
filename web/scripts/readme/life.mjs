// The life that the readme's pictures show: one invented person, Alex, and what
// the agent knows of the week. Nobody in it is real, and it is Thursday 15 April
// 2027, 08:16 in London, in every picture.
//
// Alex's mother has a birthday on Saturday. What was said, what the agent asks,
// what is planned for today, what the agent has made and what its subagents are
// doing are all of that one week, so that each picture bears out the others.

import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

export const ZONE = 'Europe/London'
const TODAY = '2027-04-15'
export const NOW = Date.parse(`${TODAY}T08:16:00+01:00`)
const at = (time) => new Date(`2027-04-${time}+01:00`).toISOString()
const today = (hour) => `${TODAY}T${hour}+01:00`
const drawn = (name) => fileURLToPath(new URL(name, import.meta.url))

// The agent's portrait, as the repository has shown it since its first readme.
export const PORTRAIT = drawn('theo.png')

// What was said the evening before, which the memory has taken in since; and this
// morning, in three parts, each the message that begins it and its reply.
const EVENING = [
  { id: 'e1', sender: 'user', text: 'Nina wants dinner one night next week.', time: at('14T21:12:00') },
  { sender: 'agent', text: 'Not Wednesday, since you swim. I’ll find a night and ask you tomorrow.', time: at('14T21:12:20') },
]
const ASKED = [
  { id: 'm1', sender: 'user', text: 'It’s Mum’s birthday on Saturday, and I still have no idea what to give her.', time: at('15T08:02:00') },
  {
    sender: 'agent',
    text: 'In January she told you that she misses painting.\n\nThe botanic garden has a watercolour morning on Saturday at 10:00, with four places left.',
    time: at('15T08:02:30'),
  },
]
const BOOKED = [
  { id: 'm2', sender: 'user', text: 'That’s it. Two places, I’ll go with her.', time: at('15T08:03:00') },
  { sender: 'agent', text: 'Both are booked, and it’s in your calendar. She kept her old brushes, so ask her to bring them.', time: at('15T08:04:10') },
]

// What the agent asks, each with the answer it recommends, where it has one, and
// why.
const NIGHT = 'Which night suits dinner with Nina?'
const THURSDAY = 'Thursday at 19:30'
const QUEUE = [
  { number: 11, revision: 1, asks: 'answer', question: NIGHT, suggestion: THURSDAY, why: 'You swim on Wednesday, and she is away from Friday.', time: at('15T08:05:00') },
  { number: 12, revision: 1, asks: 'review', question: 'Is this map of the garden ready to print?', suggestion: 'Yes, print it', why: 'It has the glasshouse, the pond and the walk between them.', file: 'garden-walk.png', time: at('15T08:10:00') },
  { number: 13, revision: 1, asks: 'comment', question: 'What should the card say?', why: 'It has to be posted today, to arrive by Saturday.', time: at('15T08:11:00') },
]

// The third part, once the first of them is answered: the message that quotes it.
const ANSWERED = [
  { id: 'm3', sender: 'user', text: `> ${NIGHT}\n${THURSDAY}`, time: at('15T08:14:00') },
  { sender: 'agent', text: 'Thursday it is. The table by the window, as in February.', time: at('15T08:14:20') },
]
// Then a reply that Alex stops: what is asked, what is written by then, and what
// Alex writes meanwhile.
export const STOPPED = {
  asks: 'How do we get to the garden?',
  says: 'By train, the 09:12 is the best of the three on Saturday. It is direct, and leaves you ten minutes for the walk from the station.\n\nIf you miss it, the 09:27 has one change, and the 09:52 would have you late for the',
  adds: 'We’ll drive, so leave the trains.',
}

// The subagents of the latest reply that started any, in the order they started.
const SUBAGENTS = [
  { title: 'Draw the walk through the garden', step: 'Writing garden-walk.png', state: 'done', started_at: at('15T08:06:00'), ended_at: at('15T08:10:00') },
  { title: 'Compare the trains on Saturday', step: 'Reading the timetable', state: 'working', started_at: at('15T08:12:00'), ended_at: null },
  { title: 'Find a table for lunch', step: 'Reading the café’s menu', state: 'working', started_at: at('15T08:13:00'), ended_at: null },
]

// What Alex has planned for today, in order, as Hudson gives a day's plans to the
// dashboard (hudson/core/schedule.py): each with when it begins and, where a plan
// has one, when it ends. One is done, one is under way, and one is to post the card
// that the agent asks about.
const PLANS = [
  { number: 1, title: 'Put the bins out', time: today('07:30'), done: true },
  { number: 2, title: 'Walk the dog', time: today('08:00'), until: today('08:30') },
  { number: 3, title: 'Team meeting', time: today('09:30'), until: today('10:15') },
  { number: 4, title: 'Lunch with Sam', time: today('12:30'), until: today('13:30') },
  { number: 5, title: 'Post Mum’s card', time: today('17:00') },
  { number: 6, title: 'Call Mum', time: today('18:30') },
]

// Hudson, the service that is installed with the server, and its planner's panel:
// its title, its icon, its size and its rows as the definition that Hudson ships
// has them, and the plans as what it holds of today.
const shipped = (name) => readFileSync(new URL(`../../../src/hudson/core/collections/${name}`, import.meta.url))
const { id, title, shown: { icon, size, shown, rows, empty } } = JSON.parse(shipped('planner.json'))
const PLANNER = {
  id, title, size, shown, rows, empty,
  icon: `data:image/svg+xml;base64,${shipped(icon).toString('base64')}`,
  days: { [TODAY]: [{ kind: 'schedule', day: TODAY, total: PLANS.length, groups: [{ items: PLANS }] }] },
}
const HUDSON = { id: 'hudson', title: 'Hudson', panels: [PLANNER], listed: [PLANNER], missed: null }

// The files under outputs/, the newest first, each with its words or the drawing
// that its picture is made from.
export const FILES = [
  { path: 'garden-walk.png', drawing: drawn('garden-walk.svg'), changed: at('15T08:10:00') },
  { path: 'saturday.md', words: '# Saturday\n', changed: at('15T08:06:00') },
  { path: 'presents.csv', words: 'year,present\n', changed: at('14T21:15:00') },
]

// The connectors of the account that the agent's latest run had, each with the
// tools that it offers.
const CONNECTORS = {
  'claude.ai Google Calendar': ['list_calendars', 'list_events', 'get_event', 'search_events', 'suggest_time', 'create_event', 'update_event'],
  'claude.ai Gmail': ['search_threads', 'get_thread', 'create_draft', 'send_message'],
}

// The order that Alex has put the dashboard's panels in, which a new install has
// otherwise: the planner next to what the agent asks, and not last, and the newest
// files before the usage. The connectors' follow.
const ORDER = ['queue', 'hudson.planner', 'memory', 'context', 'files', 'usage', 'subagents']

// The moments of the morning that a picture may show, by what was said by then.
const MOMENTS = {
  asked: ASKED,
  booked: [...ASKED, ...BOOKED],
  answered: [...ASKED, ...BOOKED, ...ANSWERED],
}

// This life at one of its moments, as the scripted server's state has it
// (e2e/stub.mjs), with the files where they lie on disk.
export function lifeOf(outputs, moment) {
  const isAnswered = moment === 'answered'
  return {
    names: { confirmed: true, agent: 'Theo', user: 'Alex', photo: 'theo' },
    session: 'morning',
    messages: MOMENTS[moment].map((message) => ({ id: null, ...message })),
    context: { tokens: 18_400, window: 200_000 },
    earlier: EVENING.toReversed().map((message) => ({ session: 'evening', ...message })),
    earlierSessions: { evening: { consolidation: 'done', wrapped_up_at: at('15T04:00:00'), wrapped_up_by: 'schedule' } },
    memory: { latest: 'done', updated_at: at('15T04:02:00'), day_start_hour: 4, next_update_at: at('16T04:00:00') },
    usage: { window: 604_800, used: 0.24, resets_at: at('18T09:00:00'), read_at: at('15T08:04:10') },
    queue: QUEUE.map((item) => ({ ...item, answered: isAnswered && item.question === NIGHT })),
    subagents: structuredClone(SUBAGENTS),
    outputs: structuredClone(outputs),
    mcpServers: { servers: Object.entries(CONNECTORS).map(([name, tools]) => ({ name, status: 'connected', from: 'account', tools })), seen_at: at('15T08:04:10'), connectors: true },
    services: [HUDSON],
    panelsOrder: ORDER,
    panelsShown: Object.fromEntries(Object.keys(CONNECTORS).map((name) => [`account:${name}`, true])),
  }
}
