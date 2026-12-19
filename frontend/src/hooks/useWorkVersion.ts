import { useQuery } from '@tanstack/react-query'

import { getWorkVersion } from '../api/works'

/** 作品のバージョンを取得する。 */
export function useWorkVersion(workId: string, number: number) {
  return useQuery({
    queryKey: ['work-version', workId, number],
    queryFn: () => getWorkVersion(workId, number),
    retry: false,
  })
}
