const MEDIUM_LABELS: Record<string, string> = {
  kawaraban: '瓦版',
  tatefuda: '立て札',
}

export const MEDIUM_OPTIONS = [
  { value: 'kawaraban', label: '瓦版' },
  { value: 'tatefuda', label: '立て札' },
] as const

/** 媒体の表示名。 */
export function mediumLabel(medium: string): string {
  return MEDIUM_LABELS[medium] ?? '不明な媒体'
}

const REGENERABLE_ELEMENTS: Record<string, string[]> = {
  kawaraban: ['title', 'headline', 'body', 'background', 'illustration'],
  tatefuda: ['title', 'body', 'background'],
}

/** 部分再生成できる構成要素（媒体仕様にあるもの）。 */
export function regenerableElements(medium: string): string[] {
  return REGENERABLE_ELEMENTS[medium] ?? []
}
