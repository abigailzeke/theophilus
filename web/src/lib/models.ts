// The models as Settings and the composer's menu show them. shapeModels()
// shapes the untrusted JSON of GET or PUT /api/models into the shown
// roles, onFable() says whether a row runs on Fable, menuChoices() gives a
// role's models as the menu lists them, modelLabel() writes a model's name
// as the menu does, and refusedModel() reads the model a message refusal
// names.

import type { ModelChoice, ModelRole } from './api'
import { W } from './words'

// The roles Settings shows, in the server's order: the conversation, the
// memory's updates, and the subagents, which the agent starts for parts of
// its work. The composer's menu shows the first alone.
export const SHOWN_ROLES = ['conversation', 'memory', 'subagents'] as const

const object = (value: unknown): Record<string, unknown> | null =>
  value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
const text = (value: unknown): string | null => (typeof value === 'string' ? value : null)

function choicesOf(value: unknown): ModelChoice[] {
  if (!Array.isArray(value)) return []
  const choices: ModelChoice[] = []
  for (const each of value) {
    const shaped = object(each)
    if (!shaped || typeof shaped.label !== 'string') continue
    if (shaped.name !== null && typeof shaped.name !== 'string') continue
    choices.push({ name: shaped.name, label: shaped.label })
  }
  return choices
}

// Returns the shown roles present in the answer, in SHOWN_ROLES order. A
// missing role is left out.
export function shapeModels(raw: unknown): ModelRole[] {
  const models = object(raw)?.models
  if (!Array.isArray(models)) return []
  const roles: ModelRole[] = []
  for (const role of SHOWN_ROLES) {
    const given = models.map(object).find((each) => each?.role === role)
    if (!given) continue
    roles.push({ role, choices: choicesOf(given.choices), chosen: text(given.chosen), default: text(given.default), last_used: text(given.last_used) })
  }
  return roles
}

// Whether a row runs on Fable: its choice is Fable, "Default" means Fable
// on this deployment, or it last ran on a Fable model.
export function onFable(role: ModelRole): boolean {
  const chosen = role.chosen === null ? role.default : role.chosen
  const label = role.choices.find((choice) => choice.name !== null && choice.name === role.chosen)?.label ?? null
  return [chosen, label, role.last_used].some((each) => each !== null && /fable/i.test(each))
}

// "Default", with the model it means on this deployment when the server
// gives it.
export function defaultLabel(role: ModelRole): string {
  return role.default !== null ? W.settings.modelsDefaultIs(role.default) : W.settings.modelsDefault
}

// A model as the composer's menu lists it: its value, its name as Settings
// shows it, and the line under its name, if it has one.
export interface MenuChoice {
  value: string
  label: string
  line: string | null
}

// The menu's value for a model's name, and back: Default has no name, and
// its value is empty, which no model's name is.
export const menuValue = (name: string | null): string => name ?? ''
export const modelName = (value: string): string | null => (value === '' ? null : value)

// A role's models, in the server's order, as the menu lists them. Fable
// carries the line about billing.
export function menuChoices(role: ModelRole): MenuChoice[] {
  return role.choices.map((choice) => ({
    value: menuValue(choice.name),
    label: choice.name === null ? defaultLabel(role) : choice.label,
    line: choice.name !== null && /fable/i.test(choice.name) ? W.composer.fable : null,
  }))
}

// A model's name as the composer's menu and its pill write it: the label of
// the choice that has the name, or the name itself when no choice has it,
// or while the models are not known.
export function modelLabel(name: string, role: ModelRole | null): string {
  return role?.choices.find((choice) => choice.name === name)?.label ?? name
}

// The model named in a model_unavailable refusal. The server writes "The
// model <name> is not available."; the name is taken only if it looks
// like a model name: printable ASCII, with no space.
export function refusedModel(message: string): string | null {
  const found = /^The model ([\x21-\x7e]{1,200}) is not available\b/.exec(message)
  return found ? found[1] : null
}
