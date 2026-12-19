const ELEMENT_LABELS: Record<string, string> = {
  title: '表題',
  headline: '見出し',
  body: '本文',
  publisher: '発行元',
  issue_date: '発行日',
  background: '背景',
  illustration: '挿絵',
}

/** 作品の構成要素の表示名。 */
export function elementLabel(element: string): string {
  return ELEMENT_LABELS[element] ?? '不明'
}
