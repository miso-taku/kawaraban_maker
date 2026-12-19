import type { Job } from '../src/api/generationJobs'
import type { Commentary, WorkSummary, WorkVersion } from '../src/api/works'

/** 検証に関係する値だけを指定してジョブを作る。 */
export function aJob(overrides: Partial<Job> = {}): Job {
  return {
    job_id: 'job-1',
    kind: 'new_work',
    status: 'running',
    current_step: 'researching',
    completed_steps: [],
    revision_count: 0,
    max_revisions: 3,
    failure: null,
    result: null,
    started_at: '2026-12-20T10:00:00+09:00',
    finished_at: null,
    ...overrides,
  }
}

/** 検証に関係する値だけを指定して瓦版のバージョンを作る。 */
export function aVersion(overrides: Partial<WorkVersion> = {}): WorkVersion {
  return {
    work_id: 'w1',
    number: 1,
    parent_number: null,
    medium: 'kawaraban',
    origin: { kind: 'initial', changed_elements: ['title'], instruction: null },
    article: { title: '黒船来航', headline: '浦賀沖に異国船', body: '嘉永六年六月、浦賀沖に…' },
    publisher: '時空報知堂',
    issue_date: { display_text: '嘉永六年六月三日', precision: 'day' },
    images: {
      finished_url: '/api/works/w1/versions/1/image.png',
      thumbnail_url: '/api/assets/t1',
      background_url: '/api/assets/b1',
      illustration_url: '/api/assets/i1',
    },
    review_performed: true,
    saved_at: '2026-12-20T10:05:00+09:00',
    versions: [
      { number: 1, parent_number: null, origin_kind: 'initial', saved_at: '2026-12-20T10:05:00+09:00' },
    ],
    ...overrides,
  }
}

/** 検証に関係する値だけを指定して作品一覧の要約を作る。 */
export function aWorkSummary(overrides: Partial<WorkSummary> = {}): WorkSummary {
  return {
    work_id: 'w1',
    event_query: '黒船来航',
    official_name: '黒船来航（ペリー来航）',
    medium: 'kawaraban',
    issue_date_text: '嘉永六年六月三日',
    latest_version_number: 2,
    thumbnail_url: '/api/assets/t1',
    created_at: '2026-12-20T10:05:00+09:00',
    ...overrides,
  }
}

/** 検証に関係する値だけを指定して歴史解説を作る。 */
export function aCommentary(overrides: Partial<Commentary> = {}): Commentary {
  return {
    official_name: '黒船来航（ペリー来航）',
    location: '相模国浦賀沖',
    summary: 'ペリー提督率いる米国艦隊が浦賀沖に来航した。',
    background: '鎖国体制下の幕末、開国を求める外圧が強まっていた。',
    reporting_point: {
      date_text: '嘉永六年六月四日',
      place: '江戸',
      selection_reason: '来航の翌日に江戸へ第一報が届いたと考えられるため',
    },
    uncertainties: ['江戸に第一報が届いた正確な日時は資料により異なる'],
    claims: [
      {
        text: '浦賀沖に異国船が現れた',
        kind: 'fact',
        target: 'headline',
        sources: ['s1'],
        note: '',
      },
      {
        text: '町人は驚き騒いだ',
        kind: 'inference',
        target: 'body',
        sources: [],
        note: '当時の記録から推測',
      },
      {
        text: '「いかなる黒き船ぞ」',
        kind: 'fiction',
        target: 'body',
        sources: [],
        note: '読み物としての脚色',
      },
    ],
    sources: [
      {
        id: 's1',
        title: '浦賀奉行所の記録',
        origin: 'web',
        url: 'https://example.com/uraga',
        retrieved_at: '2026-12-20T09:00:00+09:00',
        excerpt: '六月三日、浦賀沖に黒船四隻あらわる',
      },
    ],
    later_developments: [],
    review: { performed: true, mandatory_passed: {}, scores: {} },
    disclaimer: 'この作品は史実に基づいてAIが創作したものです。',
    ...overrides,
  }
}
