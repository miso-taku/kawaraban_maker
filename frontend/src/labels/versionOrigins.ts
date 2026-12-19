const VERSION_ORIGIN_LABELS: Record<string, string> = {
  initial: '新規生成',
  regeneration: '部分再生成',
  manual_edit: '手動編集',
  image_replacement: '画像の差し替え',
}

/** バージョンの由来の表示名。 */
export function versionOriginLabel(kind: string): string {
  return VERSION_ORIGIN_LABELS[kind] ?? '不明'
}
