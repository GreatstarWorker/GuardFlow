import taxonomyData from '@/generated/taxonomy.json'

export interface TaxonomyEntry {
  key: string
  label: string
  family: string
  color: string
  fallback: string
}

const entries = taxonomyData as TaxonomyEntry[]
const fallbackEntry: TaxonomyEntry = {
  key: 'attack_uncertain',
  label: 'Known Attack Pending Classification',
  family: 'Generic Attack',
  color: 'color-warning',
  fallback: 'attack_uncertain'
}

const entryByKey = new Map(entries.map((entry) => [entry.key, entry]))
const fallbackByKey = new Map(entries.map((entry) => [entry.key, entry.fallback]))

export const taxonomyEntries: readonly TaxonomyEntry[] = entries

export function isKnownAttackType(key: string): boolean {
  return entryByKey.has(key)
}

export function normalizeAttackType(key: string): string {
  const trimmed = key.trim()
  if (trimmed === 'normal') return 'normal'
  if (entryByKey.has(trimmed)) return trimmed

  const normalized = trimmed.toLowerCase()
  if (normalized === 'normal') return 'normal'
  if (entryByKey.has(normalized)) return normalized

  if (normalized === 'unknown' || normalized === 'unknown_suspect') {
    return 'unknown_anomaly'
  }
  if (normalized === 'attack' || normalized === 'known_attack' || normalized === 'suspect_attack') {
    return 'attack_uncertain'
  }
  return 'attack_uncertain'
}

export function getTaxonomyEntry(key: string): TaxonomyEntry {
  const normalized = normalizeAttackType(key)
  return entryByKey.get(normalized) ?? entryByKey.get(fallbackByKey.get(normalized) ?? '') ?? fallbackEntry
}

export function getAttackTypeLabel(key: string): string {
  if (key.trim() === 'normal') return 'Normal'
  return getTaxonomyEntry(key).label
}

export function getAttackTypeFamily(key: string): string {
  if (key.trim() === 'normal') return 'Benign'
  return getTaxonomyEntry(key).family
}

export function getAttackTypeColorClass(key: string): string {
  if (key.trim() === 'normal') return 'color-normal'
  return getTaxonomyEntry(key).color
}
