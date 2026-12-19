/** 項目ごとの入力エラー（400 INVALID_INPUT）。 */
export interface FieldError {
  field: string
  message: string
}

interface ErrorBody {
  error?: {
    code?: string
    message?: string
    details?: { errors?: FieldError[]; elements?: string[] }
  }
}

/** APIの共通エラー形式（またはネットワーク異常）を表す。 */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fieldErrors: FieldError[]
  /** 組版の枠からはみ出した構成要素（422 LAYOUT_OVERFLOW）。 */
  readonly elements: string[]

  constructor(
    status: number,
    code: string,
    message: string,
    fieldErrors: FieldError[] = [],
    elements: string[] = [],
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fieldErrors = fieldErrors
    this.elements = elements
  }
}

interface RequestOptions {
  method?: string
  body?: unknown
}

/** JSON APIを呼ぶ。失敗は ApiError を投げる。 */
export async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const init: RequestInit = {}
  if (options.method) init.method = options.method
  if (options.body !== undefined) {
    init.headers = { 'Content-Type': 'application/json' }
    init.body = JSON.stringify(options.body)
  }

  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'サーバーに接続できませんでした')
  }

  const payload: unknown = await response.json().catch(() => undefined)
  if (response.ok) {
    return payload as T
  }
  const error = (payload as ErrorBody | undefined)?.error
  if (error?.code && error.message) {
    throw new ApiError(
      response.status,
      error.code,
      error.message,
      error.details?.errors ?? [],
      error.details?.elements ?? [],
    )
  }
  throw new ApiError(response.status, 'UNEXPECTED_RESPONSE', '予期しない応答を受け取りました')
}
