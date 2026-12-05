import {
  getRequestURL,
  getMethod,
  getRequestHeader,
  readRawBody,
  setResponseStatus,
  setResponseHeader,
  appendResponseHeader,
  createError
} from 'h3'

const allowedOrigins = new Set(
  (process.env.ARCADE_ALLOWED_ORIGINS || '')
    .split(',')
    .map(origin => origin.trim())
    .filter(Boolean)
)

export default defineEventHandler(async (event) => {
  const path = getRequestURL(event).pathname
  const method = getMethod(event)

  const allowed =
    (method === 'GET' &&
      /^\/api\/(health|me|leaderboard\/(mystery|kitchen|quiz)|games\/(mystery|kitchen|quiz)\/games\/[a-f0-9]{32})$/.test(path))
    ||
    (method === 'POST' &&
      /^\/api\/(auth\/(register|login|refresh|logout|logout-everywhere|forgot|reset)|account\/(password|username|delete)|games\/(mystery|kitchen|quiz)\/games(\/[a-f0-9]{32}\/(ask|search|files|accuse|confirm|cook|answer))?)$/.test(path))

  if (!allowed) {
    throw createError({
      statusCode: 404,
      statusMessage: 'Unknown API endpoint'
    })
  }

  // Validate browser origin on every state-changing request.
  if (method === 'POST') {
    const origin = getRequestHeader(event, 'origin')

    if (!origin || !allowedOrigins.has(origin)) {
      throw createError({
        statusCode: 403,
        statusMessage: 'Untrusted request origin'
      })
    }
  }

  const headers: Record<string, string> = {
    'content-type': 'application/json'
  }

  const cookie = getRequestHeader(event, 'cookie')

  if (cookie) {
    headers.cookie = cookie
  }

  try {
    const response = await fetch(
      (process.env.ARCADE_GATEWAY_URL || 'http://127.0.0.1:8100') + path,
      {
        method,
        headers,
        body: method === 'POST'
          ? (await readRawBody(event)) || '{}'
          : undefined,
        redirect: 'manual',
        signal: AbortSignal.timeout(100000)
      }
    )

    setResponseStatus(event, response.status)

    for (const key of [
      'content-type',
      'cache-control',
      'retry-after',
      'x-request-id',
      'x-content-type-options'
    ]) {
      const value = response.headers.get(key)
      if (value) setResponseHeader(event, key, value)
    }

    for (const value of response.headers.getSetCookie()) {
      appendResponseHeader(event, 'set-cookie', value)
    }

    return await response.text()

  } catch {
    throw createError({
      statusCode: 503,
      statusMessage: 'Gateway unavailable'
    })
  }
})