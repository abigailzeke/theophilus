// The states the look tool captures: each scene in SCENES on each device,
// in each theme, named scene.device.theme, as conversation.phone.dark.
// Every state is reached from a stub and a page of its own. A scene's
// `before` sets the stub, or the page, before the App is opened, and its
// `reach` drives the App there once it has opened. Each step gets the
// state's { page, stub, app, recorded, quiet }: `recorded` is a promise
// that settles only once the state is recorded, for a turn or the agent's
// first words to wait on, and quiet() waits until the page has begun no
// request for a moment. A new state is one more line in SCENES.

import { logEntries, ODD_ID } from './log-entries.mjs'

// Every clock the look tool holds is held here: a Wednesday noon in London.
export const HELD_AT = Date.parse('2026-12-09T12:00:00Z')

export const DEVICES = {
  phone: { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
  desktop: { width: 1440, height: 900, deviceScaleFactor: 2, isMobile: false, hasTouch: false },
}

export const THEMES = ['light', 'dark']

const SCENES = {
  // The first start.
  'first-start': { reach: names },
  'first-start-empty': { reach: namesEmpty },
  'first-start-taken': { before: nameTaken, reach: namesTaken },
  'first-start-unreachable': { before: namesUnanswered, reach: unreachable },
  'first-start-refused': { before: addressRefused, reach: addressRefusedShown },
  photo: { before: withPhoto, reach: photoShown },
  'photo-unreadable': { reach: photoUnreadable },
  'first-words-writing': { before: firstWordsWriting, reach: firstWordsShown },
  'first-words': { before: firstWordsWritten, reach: suggestionsShown },
  'first-words-failed': { before: firstWordsFailing, reach: firstWordsGone },

  // The conversation.
  conversation: { before: ines, reach: conversation },
  'reply-in-progress': { before: replyWritten, reach: replyInProgress },
  'update-held': { before: replyElsewhere, reach: updateHeld },
  'context-half': { before: halfFull, reach: contextHalf },
  'update-question': { before: ines, reach: updateQuestion },
  'updating-memory': { before: slowUpdate, reach: updatingMemory },
  'update-refused': { before: ines, reach: updateRefused },
  banner: { before: ines, reach: serverSilent },
  'message-failed': { before: (context) => failedTurn(context, 'provider_unavailable', 'The provider could not take the message, and nothing reached the Model.'), reach: messageFailure },
  'message-refused': { before: refusedMessage, reach: messageFailure },
  'message-id-taken': { before: (context) => failedTurn(context, 'id_taken', 'Another message holds this message’s ID.'), reach: messageFailure },
  'model-refused': { before: (context) => failedTurn(context, 'model_unavailable', 'The model opus is not available.'), reach: messageFailure },
  'unsaved-session': { before: unsaved, reach: unsavedShown },
  'unsaved-retry-refused': { before: unsaved, reach: unsavedRetryRefused },

  // The permission request.
  request: { before: (context) => asked(context, FARE_REQUEST), reach: requestShown },
  'request-no-always': { before: (context) => asked(context, { ...FARE_REQUEST, grants: [] }), reach: requestShown },
  'request-more': { before: (context) => asked(context, FARE_REQUEST, LINT_REQUEST), reach: requestMore },
  'request-over-settings': { before: ines, reach: requestOverSettings },
  'request-over-log': { before: withLog, reach: requestOverLog },

  // Settings.
  settings: { before: ines, reach: settings },
  'settings-session': { before: ines, reach: (context) => settingsAt(context, '#settings-section-session') },
  'settings-you': { before: ines, reach: (context) => settingsAt(context, '#settings-section-you') },
  'settings-log': { before: ines, reach: (context) => settingsAt(context, '#settings-section-log') },
  'settings-unreadable': { before: settingsUnreadable, reach: settingsUnreadableShown },
  models: { before: ines, reach: (context) => settingsAt(context, '#settings-models') },
  connections: { before: withConnections, reach: (context) => settingsAt(context, '#settings-connections') },
  'connections-invalid': { before: withConnections, reach: connectionInvalid },

  // The log.
  log: { before: withLog, reach: log },
  'log-filters': { before: withLog, reach: logFilters },
  'log-entry': { before: withLog, reach: logEntry },
  'log-message': { before: withLog, reach: logOfMessage },
  'log-unavailable': { before: logUnavailable, reach: logUnavailableShown },
}

export const STATES = Object.entries(SCENES).flatMap(([scene, steps]) =>
  Object.entries(DEVICES).flatMap(([device, viewport]) => THEMES.map((theme) => ({ name: `${scene}.${device}.${theme}`, viewport, theme, ...steps }))),
)

// The sample use case of the drives: a trip to Florence, with its user and
// agent, Ines and Rowan, whose conversation crosses midnight.
const MINUTE = 60 * 1000
const at = (minutes) => new Date(HELD_AT + minutes * MINUTE).toISOString()
const FIRST = 'Hello Ines, I’m Rowan. I remember what you tell me, since every message is kept. How would you like me to be?'
const FARE = 'curl -s "https://fares.example.com/v1/fares?from=Firenze+SMN&to=Siena&date=2027-05-15"'
const CONVERSATION = [
  { id: 'first_words', sender: 'agent', text: FIRST, time: at(-12 * 60 - 14) },
  { id: 'a1', sender: 'user', text: 'Calm and brief, please. I’m in Florence from the 14th of May, for five days. Can you plan my mornings?', time: at(-12 * 60 - 13) },
  {
    id: null,
    sender: 'agent',
    text: 'Gladly. You like places with history, so oldest first:\n\n1. **Friday**, the Baptistery, at 8:15\n2. **Saturday**, the Duomo, before the queues\n3. **Sunday**, the Uffizi, booked for 8:30',
    time: at(-12 * 60 - 12),
  },
  { id: 'a2', sender: 'user', text: 'Is the Uffizi open early on a Sunday?', time: at(-25) },
  { id: null, sender: 'agent', text: 'Yes, from 8:15. Yours is booked for 8:30.', time: at(-24) },
]
const GRANTS = [
  { id: '1d2c3b4a5f6e7d8c9b0a1f2e3d4c5b6a', tool: 'WebFetch', host: 'fares.example.com' },
  { id: '2e3d4c5b6a7f8e9d0c1b2a3f4e5d6c7b', tool: 'Read', path: '/Users/sample/Workspace/booking.pdf' },
  { id: '3f4e5d6c7b8a9f0e1d2c3b4a5f6e7d8c', tool: 'Bash', family: 'git' },
]
const FARE_REQUEST = {
  id: 'a7c1e5f3b9d2486a8c0e4f6a2b8d1c3e',
  tool: 'Bash',
  input: { command: FARE, description: 'Look up today’s train fare from Florence to Siena' },
  grants: [{ tool: 'Bash', family: 'curl' }],
  seconds_left: 570,
}
const LINT_REQUEST = {
  id: 'b8d2f6a4c0e3597b9d1f5a7b3c9e2d4f',
  tool: 'Bash',
  input: { command: 'make lint', description: 'Lint the itinerary’s scripts' },
  grants: [{ tool: 'Bash', family: 'make' }],
  seconds_left: 570,
}
const CONNECTIONS = {
  servers: [
    { name: 'calendar', kind: 'program', command: 'npx', arguments: 2, scheme: null, host: null, env: ['CALENDAR_TOKEN'] },
    { name: 'fares', kind: 'url', command: null, arguments: null, scheme: 'https', host: 'fares.example.com', env: [] },
  ],
  connectors: { on: true, chosen: null, deployment: true },
  found: [{ name: 'notes', kind: 'program', command: 'uvx', arguments: 1, scheme: null, host: null }],
}
const SEEN = {
  servers: [
    { name: 'calendar', status: 'connected', from: 'server_list', tools: ['list_events', 'create_event'] },
    { name: 'fares', status: 'needs-auth', from: 'server_list', tools: null },
    { name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: ['search_threads', 'get_thread'] },
  ],
  seen_at: at(-30),
  connectors: true,
}
// A picture for the agent's photo, of nobody: a hill under the sun.
const PICTURE =
  '<svg xmlns="http://www.w3.org/2000/svg" width="768" height="768" viewBox="0 0 768 768"><rect width="768" height="768" fill="#9cc3d5"/><circle cx="560" cy="220" r="90" fill="#f2d06b"/><path d="M0 560 Q200 380 400 520 T768 470 V768 H0 Z" fill="#5b7f4a"/></svg>'

// --- What the stub holds before the App opens.

function ines({ stub }) {
  Object.assign(stub.state, {
    names: { confirmed: true, agent: 'Rowan', user: 'Ines' },
    session: 'look-session',
    messages: structuredClone(CONVERSATION),
    context: { tokens: 34000, window: 200000 },
    grants: structuredClone(GRANTS),
    memory: { latest: 'done', updated_at: at(-8 * 60), day_start_hour: 4, next_update_at: at(16 * 60) },
  })
  stub.state.models.chosen = { conversation: 'opus' }
  stub.state.models.used = { conversation: 'claude-opus-5-5', memory: 'claude-haiku-5-5' }
}

function nameTaken({ stub }) {
  stub.state.taken = { agent: 'Ada' }
}

function namesUnanswered({ page }) {
  return answer(page, '/api/names', (request) => request.abort())
}

function addressRefused({ stub }) {
  stub.state.refuseApiHost = true
}

function withPhoto({ stub, page }) {
  stub.state.names = { ...stub.state.names, photo: 'look-photo' }
  return answer(page, '/api/agent-photo', (request) => request.respond({ status: 200, contentType: 'image/svg+xml', body: PICTURE }))
}

function firstWordsWriting({ stub, recorded }) {
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.firstWords(async (words) => {
    words.piece('Hello Ines, I’m Rowan. ')
    await recorded
  })
}

function firstWordsWritten({ stub }) {
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'look-session'
  stub.state.messages = [CONVERSATION[0]]
  stub.state.context = { tokens: 2000, window: 200000 }
}

// The first words fail as the App watches them: a piece, a wait until the
// App is watching, and then the error.
function firstWordsFailing({ stub }) {
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.firstWords(async (words) => {
    words.piece('Hello Ines, I’m Rowan. ')
    await waitUntil(() => stub.state.writing?.watchers.size > 0, 'the App to watch the agent’s first words')
    words.error('provider_unavailable', 'The provider could not be reached, so the agent’s first words were not written.')
  })
}

function replyWritten(context) {
  ines(context)
  context.stub.script(async (turn) => {
    turn.record()
    turn.piece('I’ll look it up now. The 9:10 from Santa Maria ')
    await context.recorded
  })
}

async function replyElsewhere(context) {
  ines(context)
  await sendElsewhere(context, async (turn) => {
    turn.record()
    turn.piece('Let me think. ')
    await context.recorded
  })
}

function halfFull(context) {
  ines(context)
  context.stub.state.context = { tokens: 120000, window: 200000 }
}

function slowUpdate(context) {
  ines(context)
  context.stub.state.newSessionDelay = 10 * 60 * 1000
}

function failedTurn(context, kind, message) {
  ines(context)
  context.stub.script(async (turn) => {
    turn.record()
    turn.error(kind, message)
  })
}

function refusedMessage(context) {
  ines(context)
  context.stub.script(async (turn) => turn.refuse(400, 'message_refused', "a message's text holds half of a surrogate pair, which is not text"))
}

function unsaved(context) {
  ines(context)
  context.stub.state.unsaved = [{ id: '5b9c2d7e1f3a4b6c8d0e2f4a6b8c0d1e', wrapped_up_at: at(-14 * 60 - 20) }]
  context.stub.state.memory = { ...context.stub.state.memory, latest: 'failed' }
}

function asked(context, ...requests) {
  ines(context)
  context.stub.script(asking(context, requests))
}

function asking({ recorded }, requests) {
  return async (turn) => {
    turn.record()
    turn.piece('I’ll look it up now. ')
    for (const request of requests) turn.permission(structuredClone(request))
    await recorded
  }
}

function withLog(context) {
  ines(context)
  context.stub.state.messages = [
    { id: ODD_ID, sender: 'user', text: 'Book the train to Florence.\nAnd a room near the Duomo.', time: at(-6) },
    { id: null, sender: 'agent', text: 'I could not book it: the command was denied.', time: at(-6 + 0.2) },
  ]
  context.stub.keepEntries(logEntries(HELD_AT))
  context.stub.state.logDropped = 3
}

function logUnavailable(context) {
  withLog(context)
  context.stub.state.logUnavailable = true
}

function settingsUnreadable(context) {
  ines(context)
  context.stub.state.settingsUnreadable = true
}

function withConnections(context) {
  ines(context)
  context.stub.state.connections = structuredClone(CONNECTIONS)
  context.stub.state.mcpServers = structuredClone(SEEN)
}

// --- What a user does once the App has opened.

async function names({ page }) {
  await page.waitForSelector('#name-user')
}

async function namesEmpty({ page }) {
  await names({ page })
  await page.click('.names-form button[type=submit]')
  await page.waitForSelector('#name-user-error')
}

async function namesTaken({ page }) {
  await names({ page })
  await page.type('#name-agent', 'Ada')
  await page.type('#name-user', 'Ines')
  await page.click('.names-form button[type=submit]')
  await waitText(page, '#name-agent-error', 'already in use')
}

async function unreachable({ page }) {
  await page.waitForSelector('.centre [role=alert]')
}

async function addressRefusedShown({ page }) {
  await page.waitForSelector('.open-refused')
}

async function photoShown({ page }) {
  await page.waitForFunction(() => document.querySelector('.names .portrait-photo')?.naturalWidth > 0)
}

async function photoUnreadable({ page, app }) {
  await names({ page })
  const field = await page.$('.names-figure input[type=file]')
  await field.uploadFile(`${app}/manifest.webmanifest`)
  await page.waitForSelector('.photo-control .form-error')
}

async function firstWordsShown({ page }) {
  await waitText(page, '.bubble-agent', 'Hello Ines')
  await page.waitForSelector('.replying')
}

async function suggestionsShown({ page }) {
  await page.waitForSelector('.suggest-answer')
}

async function firstWordsGone({ page, stub }) {
  await waitUntil(() => stub.state.firstWordsStarts === 1 && stub.state.writing === null, 'the agent’s first words to fail')
  await page.waitForFunction(() => document.querySelector('.conversation-none') && !document.querySelector('.bubble-agent'))
}

async function conversation({ page }) {
  await waitText(page, '.bubble-agent', 'Yours is booked for 8:30.')
}

async function replyInProgress(context) {
  await conversation(context)
  await send(context.page, 'Could you check the train fare to Siena?')
  await waitText(context.page, '.bubble-agent', 'Santa Maria')
}

async function updateHeld({ page }) {
  await conversation({ page })
  await page.waitForFunction(() => document.getElementById('update-now')?.getAttribute('aria-disabled') === 'true')
}

async function contextHalf({ page }) {
  await conversation({ page })
  await page.waitForSelector('.context-half')
}

async function updateQuestion({ page }) {
  await conversation({ page })
  await page.click('#update-now')
  await page.waitForSelector('#update-question')
}

async function updatingMemory({ page }) {
  await updateQuestion({ page })
  await page.click('#update-go')
  await waitText(page, '.top .memory-last', 'Updating memory')
}

async function updateRefused({ page, stub }) {
  await updateQuestion({ page })
  stub.state.memoryDown = true
  await page.click('#update-go')
  await page.waitForSelector('.top .memory-sentence')
}

async function serverSilent({ page }) {
  await conversation({ page })
  await answer(page, '/api/messages', (request) => request.abort())
  await page.evaluate(() => window.dispatchEvent(new Event('online')))
  await page.waitForSelector('.top .banner')
}

async function messageFailure({ page }) {
  await conversation({ page })
  await send(page, 'Sum the plan up.')
  await page.waitForSelector('.message-failure')
}

async function unsavedShown({ page }) {
  await page.waitForSelector('.unsaved')
}

async function unsavedRetryRefused({ page, stub }) {
  await unsavedShown({ page })
  stub.state.memoryDown = true
  await page.click('.unsaved button')
  await page.waitForSelector('.unsaved-sentence')
}

async function requestShown({ page }) {
  await conversation({ page })
  await send(page, 'Could you check the train fare to Siena each morning until I’ve booked?')
  await armed(page)
}

async function requestMore(context) {
  await requestShown(context)
  await context.page.waitForSelector('.request-more')
}

async function requestOverSettings(context) {
  await settings(context)
  await sendElsewhere(context, asking(context, [FARE_REQUEST]))
  await armed(context.page)
}

async function requestOverLog(context) {
  await log(context)
  await sendElsewhere(context, asking(context, [FARE_REQUEST]))
  await armed(context.page)
}

async function settings({ page, quiet }) {
  await page.waitForSelector('.bubble-agent')
  await page.click('#open-settings')
  await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
  await quiet()
}

async function settingsAt(context, selector) {
  await settings(context)
  await context.page.$eval(selector, (element) => element.scrollIntoView({ block: 'start' }))
}

async function settingsUnreadableShown(context) {
  await settingsAt(context, '.settings-permissions')
  await context.page.waitForSelector('.settings-permissions .form-error')
}

async function connectionInvalid(context) {
  await settingsAt(context, '.connection-add')
  await context.page.click('#connection-add')
  await context.page.waitForSelector('.connection-add .field-error')
}

async function log(context) {
  await settings(context)
  await context.page.click('#open-log')
  await context.page.waitForSelector('.log .entry')
}

async function logFilters(context) {
  await log(context)
  await context.page.click('.log-parts-button')
  await context.page.waitForSelector('#log-parts')
}

async function logEntry(context) {
  await log(context)
  await context.page.click('.log .entry-head')
  await context.page.waitForSelector('.log .entry-fields')
}

async function logOfMessage({ page }) {
  await waitText(page, '.bubble-agent', 'I could not book it')
  await page.click('.message-user .bubble')
  await page.waitForSelector('.message-user .message-menu button')
  await page.click('.message-user .message-menu button')
  await page.waitForSelector('.log-quote')
  await page.waitForSelector('.log .entry')
}

async function logUnavailableShown(context) {
  await settings(context)
  await context.page.click('#open-log')
  await context.page.waitForSelector('.log-failure')
}

// --- Helpers.

// A message sent from another device, whose turn the script drives; it
// returns once the stub holds the turn.
async function sendElsewhere({ stub }, script) {
  stub.script(script)
  fetch(`${stub.url}/api/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: 'look-elsewhere', text: 'Check the fare to Siena each morning, please.' }),
  })
    .then((response) => response.body?.cancel())
    .catch(() => undefined)
  await waitUntil(() => stub.state.turn !== null, 'the stub to hold the turn of a message sent from another device')
}

// Waits until found() holds, and gives up after ten seconds with an error
// that names `what` it waited for.
async function waitUntil(found, what) {
  for (let tries = 0; tries < 500; tries += 1) {
    if (found()) return
    await new Promise((resolve) => setTimeout(resolve, 20))
  }
  throw new Error(`gave up after ten seconds waiting for ${what}`)
}

// Answers the page's requests for one path with `respond`, and lets every
// other request through.
async function answer(page, pathname, respond) {
  await page.setRequestInterception(true)
  page.on('request', (request) => {
    if (request.isInterceptResolutionHandled()) return
    if (new URL(request.url()).pathname === pathname) respond(request)
    else request.continue()
  })
}

// A request on the screen, its answers armed.
async function armed(page) {
  await page.waitForFunction(() => document.querySelector('.request .answer-deny')?.disabled === false)
}

async function send(page, text) {
  await page.click('.composer-text')
  await page.type('.composer-text', text)
  await page.click('.composer-send')
}

async function waitText(page, selector, text) {
  await page.waitForFunction(
    (where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)),
    { polling: 50 },
    selector,
    text,
  )
}
