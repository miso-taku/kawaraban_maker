import { useQuery } from '@tanstack/react-query'

import { getCommentary } from '../api/works'

/** バージョンの歴史解説を取得する。 */
export function useCommentary(workId: string, number: number) {
  return useQuery({
    queryKey: ['commentary', workId, number],
    queryFn: () => getCommentary(workId, number),
    retry: false,
  })
}
