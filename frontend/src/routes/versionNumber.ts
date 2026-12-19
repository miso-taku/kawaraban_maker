/** 版番号（1以上の整数）として読めなければ null. */
export function parseVersionNumber(text: string | undefined): number | null {
  if (text === undefined || !/^[1-9][0-9]*$/.test(text)) return null
  return Number(text)
}
