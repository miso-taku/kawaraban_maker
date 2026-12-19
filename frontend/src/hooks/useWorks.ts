import { useQuery } from '@tanstack/react-query'

import { listWorks } from '../api/works'

/** 作品の一覧を取得する。 */
export function useWorks() {
  return useQuery({
    queryKey: ['works'],
    queryFn: listWorks,
    retry: false,
  })
}
