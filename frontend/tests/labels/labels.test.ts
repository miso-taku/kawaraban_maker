import { describe, expect, it } from 'vitest'

import { claimKindLabel } from '../../src/labels/claimKinds'
import { elementLabel } from '../../src/labels/elements'
import { jobStepLabel, JOB_STEP_ORDER } from '../../src/labels/jobSteps'
import { mediumLabel, MEDIUM_OPTIONS } from '../../src/labels/mediums'
import { versionOriginLabel } from '../../src/labels/versionOrigins'

describe('工程の表示名', () => {
  it.each([
    ['researching', '歴史調査中'],
    ['planning', '編集方針を決定中'],
    ['writing', '記事を執筆中'],
    ['illustrating', '挿絵を描画中'],
    ['reviewing', '歴史考証中'],
    ['revising', '修正中'],
    ['typesetting', '組版中'],
    ['saving', '保存中'],
  ])('%s は「%s」', (step, label) => {
    expect(jobStepLabel(step)).toBe(label)
  })

  it('未知の工程はAPIの値を出さず「不明な工程」にする', () => {
    expect(jobStepLabel('mystery')).toBe('不明な工程')
  })

  it('進捗に並べる工程は修正を含まず、調査から保存の順', () => {
    expect(JOB_STEP_ORDER).toEqual([
      'researching',
      'planning',
      'writing',
      'illustrating',
      'reviewing',
      'typesetting',
      'saving',
    ])
  })
})

describe('媒体の表示名', () => {
  it('瓦版と立て札', () => {
    expect(mediumLabel('kawaraban')).toBe('瓦版')
    expect(mediumLabel('tatefuda')).toBe('立て札')
  })

  it('未知の媒体は「不明な媒体」', () => {
    expect(mediumLabel('newspaper')).toBe('不明な媒体')
  })

  it('選択肢は瓦版が先頭', () => {
    expect(MEDIUM_OPTIONS.map((option) => option.value)).toEqual(['kawaraban', 'tatefuda'])
  })
})

describe('バージョンの由来の表示名', () => {
  it.each([
    ['initial', '新規生成'],
    ['regeneration', '部分再生成'],
    ['manual_edit', '手動編集'],
    ['image_replacement', '画像の差し替え'],
  ])('%s は「%s」', (kind, label) => {
    expect(versionOriginLabel(kind)).toBe(label)
  })

  it('未知の由来は「不明」', () => {
    expect(versionOriginLabel('x')).toBe('不明')
  })
})

describe('記述の分類の表示名', () => {
  it.each([
    ['fact', '史実'],
    ['inference', '推察'],
    ['fiction', '創作'],
  ])('%s は「%s」', (kind, label) => {
    expect(claimKindLabel(kind)).toBe(label)
  })

  it('未知の分類は「不明」', () => {
    expect(claimKindLabel('rumor')).toBe('不明')
  })
})

describe('構成要素の表示名', () => {
  it.each([
    ['title', '表題'],
    ['headline', '見出し'],
    ['body', '本文'],
    ['publisher', '発行元'],
    ['issue_date', '発行日'],
    ['background', '背景'],
    ['illustration', '挿絵'],
  ])('%s は「%s」', (element, label) => {
    expect(elementLabel(element)).toBe(label)
  })

  it('未知の構成要素は「不明」', () => {
    expect(elementLabel('frame')).toBe('不明')
  })
})
