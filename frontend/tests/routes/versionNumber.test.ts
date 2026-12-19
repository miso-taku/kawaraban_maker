import { describe, expect, it } from 'vitest'

import { parseVersionNumber } from '../../src/routes/versionNumber'

describe('版番号の解釈', () => {
  it.each([
    ['1', 1],
    ['12', 12],
  ])('%s は %i', (text, expected) => {
    expect(parseVersionNumber(text)).toBe(expected)
  })

  it.each(['0', '-1', '1.5', 'abc', '01', '', ' 1'])('「%s」は版番号として読めない', (text) => {
    expect(parseVersionNumber(text)).toBeNull()
  })

  it('指定がなければ読めない', () => {
    expect(parseVersionNumber(undefined)).toBeNull()
  })
})
