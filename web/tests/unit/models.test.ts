// The Models group in Settings, a message refused
// for its model, and the log's sentences for the models' calls.

import { createApp, h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { modelLabel, refusedModel, shapeModels } from '../../src/lib/models'
import { failureFor } from '../../src/lib/store'
import { W } from '../../src/lib/words'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

const CHOICES = [
  { name: null, label: 'Default' },
  { name: 'fable', label: 'Fable' },
  { name: 'sonnet', label: 'Sonnet' },
  { name: 'opus', label: 'Opus' },
  { name: 'haiku', label: 'Haiku' },
]
const role = (name: string, given: Record<string, unknown> = {}) => ({ role: name, choices: CHOICES, chosen: null, default: null, last_used: null, ...given })

beforeEach(async () => {
  const fake = await theFake()
  fake.world.models = { models: [role('conversation'), role('memory'), role('subagents')] }
  fake.world.modelReads = []
  fake.world.modelWrites = []
  fake.world.setModels = []
  fake.world.modelsRead = 0
})

async function group() {
  const { default: ModelsGroup } = await import('../../src/components/ModelsGroup.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ModelsGroup)
  app.mount(root)
  await flush()
  return { root, app }
}

const rows = (root: Element) =>
  [...root.querySelectorAll('[data-testid=model-row]')].map((row) => {
    const select = row.querySelector('select') as HTMLSelectElement
    return {
      label: row.querySelector('label')?.textContent,
      says: row.querySelector('[data-testid=settings-says]')?.textContent,
      options: [...select.options].map((option) => option.textContent?.trim()),
      selected: select.selectedOptions[0]?.textContent?.trim(),
      last: row.querySelector('[data-testid=model-last]')?.textContent ?? null,
      fable: row.querySelector('[data-testid=model-fable]')?.textContent ?? null,
      state: row.querySelector('[data-testid=model-state]')?.textContent ?? null,
      error: row.querySelector('[role=alert]')?.textContent ?? null,
    }
  })

describe('the Models group', () => {
  it('shows the conversation, the memory and the subagents, each with its line, the choices as given and the user’s choice', async () => {
    const fake = await theFake()
    fake.world.models.models[0].chosen = 'opus'
    const { root, app } = await group()
    const seen = rows(root)
    const heading = root.querySelector('#settings-models')?.textContent
    const under = root.querySelector('[data-testid=models-takes-effect]')?.textContent
    const text = root.textContent ?? ''
    app.unmount()
    expect(heading).toBe('Models')
    expect(seen).toEqual([
      { label: 'Conversation', says: 'The agent’s replies.', options: ['Default', 'Fable', 'Sonnet', 'Opus', 'Haiku'], selected: 'Opus', last: null, fable: null, state: null, error: null },
      { label: 'Memory updates', says: 'The model that updates memory. A more capable model writes more accurate memories.', options: ['Default', 'Fable', 'Sonnet', 'Opus', 'Haiku'], selected: 'Default', last: null, fable: null, state: null, error: null },
      { label: 'Subagents', says: 'Agents that the agent starts for parts of its work.', options: ['Default', 'Fable', 'Sonnet', 'Opus', 'Haiku'], selected: 'Default', last: null, fable: null, state: null, error: null },
    ])
    expect(under).toBe('Takes effect from the next reply or memory update.')
    expect(text).not.toContain('Coming in the next update.')
  })

  it('says what Default means on this deployment, and the model each role last ran on once it has run', async () => {
    const fake = await theFake()
    fake.world.models = { models: [role('conversation', { default: 'haiku', last_used: 'claude-haiku-5-5' }), role('memory')] }
    const { root, app } = await group()
    const seen = rows(root).map(({ options, selected, last }) => ({ first: options[0], selected, last }))
    const described = root.querySelector('#model-conversation')?.getAttribute('aria-describedby')
    app.unmount()
    expect(seen).toEqual([
      { first: 'Default (haiku)', selected: 'Default (haiku)', last: 'Last used: claude-haiku-5-5' },
      { first: 'Default', selected: 'Default', last: null },
    ])
    expect(described).toBe('model-conversation-says model-conversation-last')
  })

  it('says under a row on Fable that it may be billed to usage credits, by its choice or by the model it last ran on', async () => {
    const fake = await theFake()
    fake.world.models = { models: [role('conversation', { chosen: 'fable' }), role('memory', { last_used: 'claude-fable-5-2' })] }
    const { root, app } = await group()
    const fable = rows(root).map((row) => row.fable)
    app.unmount()
    expect(fable).toEqual(['Fable may be billed to usage credits, depending on your plan.', 'Fable may be billed to usage credits, depending on your plan.'])
    fake.world.models = { models: [role('conversation', { chosen: 'sonnet', last_used: 'claude-sonnet-5-1' }), role('memory')] }
    const again = await group()
    const none = rows(again.root).map((row) => row.fable)
    again.app.unmount()
    expect(none).toEqual([null, null])
  })

  it('saves a change at once, Default as no model, saying it is saving and then saved', async () => {
    const fake = await theFake()
    fake.world.models.models[1].chosen = 'opus'
    const { root, app } = await group()
    const select = root.querySelector('#model-conversation') as HTMLSelectElement
    select.value = 'haiku'
    select.dispatchEvent(new Event('change'))
    await nextTick()
    const saving = rows(root)[0].state
    await flush()
    const savedRows = rows(root)
    const memory = root.querySelector('#model-memory') as HTMLSelectElement
    memory.value = ''
    memory.dispatchEvent(new Event('change'))
    await flush()
    const after = rows(root)
    app.unmount()
    expect(saving).toBe('Saving…')
    expect([savedRows[0].selected, savedRows[0].state]).toEqual(['Haiku', 'Saved.'])
    expect(fake.world.setModels).toEqual([
      { role: 'conversation', model: 'haiku' },
      { role: 'memory', model: null },
    ])
    expect([after[1].selected, after[1].state, after[0].state]).toEqual(['Default', 'Saved.', null])
  })

  it('says a failed save, reads the server again and shows what it holds', async () => {
    const fake = await theFake()
    fake.world.modelWrites = [{ ok: false, kind: 'unreachable' }]
    const { root, app } = await group()
    const before = fake.world.modelsRead
    const select = root.querySelector('#model-conversation') as HTMLSelectElement
    select.value = 'opus'
    select.dispatchEvent(new Event('change'))
    await flush()
    const seen = rows(root)[0]
    const value = (root.querySelector('#model-conversation') as HTMLSelectElement).value
    app.unmount()
    expect([seen.error, seen.state, seen.selected, value]).toEqual(['Could not save the model. The server is not responding.', null, 'Default', ''])
    expect(fake.world.modelsRead).toBe(before + 1)
  })

  it('shows a choice while it saves, and takes no other meanwhile: that select shows again what it showed, though drawn again', async () => {
    const fake = await theFake()
    const save = fake.api.setModel
    let answer = () => {}
    vi.spyOn(fake.api, 'setModel').mockImplementationOnce((role, model) => new Promise((resolve) => (answer = () => resolve(save(role, model)))))
    const { root, app } = await group()
    const conversation = root.querySelector('#model-conversation') as HTMLSelectElement
    const memory = root.querySelector('#model-memory') as HTMLSelectElement
    conversation.value = 'opus'
    conversation.dispatchEvent(new Event('change'))
    await flush()
    memory.value = 'haiku'
    memory.dispatchEvent(new Event('change'))
    await flush()
    const during = [conversation.value, memory.value, rows(root)[0].state]
    answer()
    await flush()
    const after = [conversation.value, memory.value, rows(root)[0].state]
    app.unmount()
    expect(during).toEqual(['opus', '', 'Saving…'])
    expect(after).toEqual(['opus', '', 'Saved.'])
    expect(fake.world.setModels).toEqual([{ role: 'conversation', model: 'opus' }])
  })

  it('reads the models each time it is shown, and says when they cannot be read', async () => {
    const fake = await theFake()
    const first = await group()
    first.app.unmount()
    fake.world.modelReads = [{ ok: false, kind: 'refused', status: 500, error: 'settings_unreadable', message: 'x' }]
    const second = await group()
    const said = second.root.querySelector('[role=alert]')?.textContent
    const shown = second.root.querySelectorAll('[data-testid=model-row]').length
    second.app.unmount()
    expect(fake.world.modelsRead).toBe(2)
    expect([said, shown]).toEqual(['Could not load the models. The settings file cannot be read.', 0])
  })

  it('reads the models again when a change of the settings is noticed, made on any device', async () => {
    const fake = await theFake()
    const { default: ModelsGroup } = await import('../../src/components/ModelsGroup.vue')
    const noticed = ref(1)
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h(ModelsGroup, { noticed: noticed.value }) })
    app.mount(root)
    await flush()
    fake.world.models = { models: [role('conversation', { chosen: 'haiku' }), role('memory')] }
    noticed.value = 2
    await flush()
    const selected = rows(root)[0].selected
    app.unmount()
    expect([fake.world.modelsRead, selected]).toEqual([2, 'Haiku'])
  })

  it('chooses, saves, refuses and reads again the subagents’ model as the others’', async () => {
    const fake = await theFake()
    const { default: ModelsGroup } = await import('../../src/components/ModelsGroup.vue')
    const noticed = ref(1)
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h(ModelsGroup, { noticed: noticed.value }) })
    app.mount(root)
    await flush()
    const choose = async (model: string) => {
      const select = root.querySelector('#model-subagents') as HTMLSelectElement
      select.value = model
      select.dispatchEvent(new Event('change'))
      await flush()
      const { selected, last, fable, state, error } = rows(root)[2]
      return [selected, last, fable, state, error]
    }
    const seen = [await choose('fable')]
    fake.world.modelWrites = [{ ok: false, kind: 'unreachable' }]
    seen.push(await choose('haiku'))
    // Another device's choice; and the model that they last ran on.
    fake.world.models = { models: [role('conversation'), role('memory'), role('subagents', { chosen: 'sonnet', last_used: 'claude-sonnet-5-1' })] }
    noticed.value = 2
    await flush()
    seen.push([rows(root)[2].selected, rows(root)[2].last])
    app.unmount()
    expect(fake.world.setModels[0]).toEqual({ role: 'subagents', model: 'fable' })
    expect(seen).toEqual([
      ['Fable', null, W.settings.modelsFable, 'Saved.', null],
      ['Fable', null, W.settings.modelsFable, null, 'Could not save the model. The server is not responding.'],
      ['Sonnet', 'Last used: claude-sonnet-5-1'],
    ])
  })

  it('shows a model set in the file by hand as it is', async () => {
    const fake = await theFake()
    fake.world.models = { models: [role('conversation', { chosen: 'claude-opus-9' }), role('memory')] }
    const { root, app } = await group()
    const seen = rows(root)[0]
    app.unmount()
    expect([seen.options.at(-1), seen.selected]).toEqual(['claude-opus-9', 'claude-opus-9'])
  })
})

describe('the models’ answer, shaped', () => {
  it('keeps the shown roles in their order, and what is of no use is left out', () => {
    expect(shapeModels({ models: [role('subagents'), role('memory', { chosen: 7 }), role('conversation'), 'x'] }).map((each) => [each.role, each.chosen])).toEqual([
      ['conversation', null],
      ['memory', null],
      ['subagents', null],
    ])
    expect(shapeModels({ models: [{ role: 'conversation', choices: [{ name: 3, label: 'x' }, { name: null, label: 'Default' }, { label: 'none' }] }] })[0].choices).toEqual([{ name: null, label: 'Default' }])
    expect(shapeModels(null)).toEqual([])
  })
})

// The conversation's row of the models, as the server gives it.
const CONVERSATION = {
  role: 'conversation' as const,
  choices: [
    { name: null, label: 'Default' },
    { name: 'fable', label: 'Fable' },
    { name: 'opus', label: 'Opus' },
  ],
  chosen: 'opus',
  default: null,
  last_used: null,
}

describe('a message refused for its model', () => {
  it('names the model as the menu writes it, says what to do, and may be sent again', () => {
    expect(failureFor({ kind: 'error', error: 'model_unavailable', message: 'The model opus is not available.' }, CONVERSATION)).toEqual({
      sentence: 'Opus is not available. Choose another model, then resend.',
      action: 'send_again',
    })
    expect(failureFor({ kind: 'error', error: 'model_unavailable', message: 'The model is not available.' }, CONVERSATION)).toEqual({
      sentence: 'The model is not available. Choose another model, then resend.',
      action: 'send_again',
    })
    expect(refusedModel('The model claude-opus-9 is not available.')).toBe('claude-opus-9')
    expect(refusedModel('The model a b is not available.')).toBeNull()
  })

  it('names a model no choice has, or any model while the models are not known, as the server does', () => {
    expect(failureFor({ kind: 'error', error: 'model_unavailable', message: 'The model claude-opus-9 is not available.' }, CONVERSATION).sentence).toBe(
      'claude-opus-9 is not available. Choose another model, then resend.',
    )
    expect(failureFor({ kind: 'error', error: 'model_unavailable', message: 'The model opus is not available.' }).sentence).toBe('opus is not available. Choose another model, then resend.')
  })

  it('is named by the store as the menu under the box names it', async () => {
    const { fake, settle } = await import('./fake')
    const { store, world } = fake()
    store.state.models = structuredClone(CONVERSATION)
    world.steps.push(() => ({ kind: 'error', error: 'model_unavailable', message: 'The model opus is not available.' }))
    store.send('When does the Uffizi open?')
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: 'Opus is not available. Choose another model, then resend.', action: 'send_again' })
  })
})

describe('a model’s name as the menu writes it', () => {
  it('is the label of the choice with that name, else the name itself', () => {
    expect(modelLabel('opus', CONVERSATION)).toBe('Opus')
    expect(modelLabel('fable', CONVERSATION)).toBe('Fable')
    expect(modelLabel('claude-opus-9', CONVERSATION)).toBe('claude-opus-9')
    expect(modelLabel('opus', null)).toBe('opus')
  })
})

const entry = (component: string, name: string, fields: Record<string, LogValue>, outcome: string | null = 'ok'): LogEntry => ({
  id: 1,
  time: '2026-12-13T09:00:00.000+08:00',
  level: 'info',
  component,
  name,
  message_id: null,
  session: null,
  task: null,
  duration_ms: 1,
  outcome,
  repeated: 1,
  last_time: null,
  fields: Object.entries(fields),
})
const says = (component: string, name: string, fields: Record<string, LogValue>, outcome: string | null = 'ok') => plain(sentenceOf(entry(component, name, fields, outcome)))

describe('the log, for the models', () => {
  it('says each new call as a short past-tense sentence, with its numbers', () => {
    expect(says('api_server', 'provider.models', { count: 5 })).toBe('Read the model choices: 5 choices.')
    expect(says('user_settings', 'user_settings.set_model', { caller: 'api_server', field: 'conversation', model: 'opus' })).toBe('The API server set the conversation model to opus.')
    expect(says('user_settings', 'user_settings.set_model', { caller: 'api_server', field: 'memory' })).toBe('The API server set the memory model to Default.')
    expect(says('user_settings', 'user_settings.set_model', { caller: 'api_server', field: 'memory' }, 'SettingsUnreadable')).toBe('Setting the memory model for the API server failed: the settings file cannot be read.')
    expect(says('chat_turn', 'provider.submit', { reason: 'model_unavailable' }, 'ModelUnavailable')).toBe('Sending your message to the agent failed: the model is not available.')
    expect(says('api_server', 'request', { method: 'PUT', route: '/api/models', status: 200 })).toBe('Answered the App’s request PUT /api/models: 200.')
    expect(W.log.components.provider).toBe('Agent runtime')
  })
})
