const JOB_STEP_LABELS: Record<string, string> = {
  researching: '歴史調査中',
  planning: '編集方針を決定中',
  writing: '記事を執筆中',
  illustrating: '挿絵を描画中',
  reviewing: '歴史考証中',
  revising: '修正中',
  typesetting: '組版中',
  saving: '保存中',
}

/** 進捗に並べる工程（修正は考証の工程の中で表す）。 */
export const JOB_STEP_ORDER = [
  'researching',
  'planning',
  'writing',
  'illustrating',
  'reviewing',
  'typesetting',
  'saving',
] as const

/** 工程の表示名。APIの値を画面に直接出さない。 */
export function jobStepLabel(step: string): string {
  return JOB_STEP_LABELS[step] ?? '不明な工程'
}
