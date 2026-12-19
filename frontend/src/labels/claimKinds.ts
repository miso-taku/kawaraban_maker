const CLAIM_KIND_LABELS: Record<string, string> = {
  fact: '史実',
  inference: '推察',
  fiction: '創作',
}

/** 記述の分類（史実・推察・創作）の表示名。 */
export function claimKindLabel(kind: string): string {
  return CLAIM_KIND_LABELS[kind] ?? '不明'
}
