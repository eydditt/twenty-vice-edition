import { appendResponseHeader, createError, defineEventHandler, getHeader, getRequestURL, readRawBody, send, sendNoContent, setResponseHeader, setResponseStatus } from 'h3'
import { request as requestHttp, type IncomingHttpHeaders } from 'node:http'
import { request as requestHttps } from 'node:https'
import { allowedEndpoint } from '../utils/proxy-policy'

const forwardedRequestHeaders = ['accept', 'content-type', 'cookie', 'origin', 'sec-fetch-site', 'x-csrf-token']
const forwardedResponseHeaders = ['content-type', 'retry-after', 'x-csrf-token']
const maxBodyBytes = 16_384

function relay(target: URL, method: string, headers: Record<string, string>, body?: string) {
  return new Promise<{ status: number; headers: IncomingHttpHeaders; content: string }>((resolve, reject) => {
    const transport = target.protocol === 'https:' ? requestHttps : requestHttp
    const request = transport(target, { method, headers, signal: AbortSignal.timeout(30_000) }, (response) => {
      const chunks: string[] = []
      response.setEncoding('utf8')
      response.on('data', (chunk: string) => chunks.push(chunk))
      response.once('error', reject)
      response.once('end', () => resolve({ status: response.statusCode ?? 502, headers: response.headers, content: chunks.join('') }))
    })
    request.once('error', reject)
    request.end(body)
  })
}

export default defineEventHandler(async (event) => {
  const requestURL = getRequestURL(event, { xForwardedHost: false, xForwardedProto: false })
  const path = requestURL.pathname.slice('/api'.length)
  const method = event.method.toUpperCase()
  if (!allowedEndpoint(path, method)) {
    throw createError({ statusCode: 404, statusMessage: 'API route not found.' })
  }

  const config = useRuntimeConfig(event)
  const backend = new URL(config.backendOrigin)
  const frontend = new URL(config.frontendOrigin)
  if (!['http:', 'https:'].includes(backend.protocol) || backend.username || backend.password) {
    throw createError({ statusCode: 503, statusMessage: 'Game service unavailable.' })
  }
  const target = new URL(path + requestURL.search, backend.origin)
  const headers: Record<string, string> = { host: frontend.host }
  for (const name of forwardedRequestHeaders) {
    const value = getHeader(event, name)
    if (value) headers[name] = value
  }

  let body: string | undefined
  if (method !== 'GET') {
    if (Number(getHeader(event, 'content-length')) > maxBodyBytes) {
      throw createError({ statusCode: 413, statusMessage: 'Request body is too large.' })
    }
    body = await readRawBody(event)
    if (body && new TextEncoder().encode(body).byteLength > maxBodyBytes) {
      throw createError({ statusCode: 413, statusMessage: 'Request body is too large.' })
    }
  }

  let upstream: Awaited<ReturnType<typeof relay>>
  try {
    upstream = await relay(target, method, headers, body)
  } catch {
    throw createError({ statusCode: 503, statusMessage: 'Game service unavailable.' })
  }
  if (upstream.status >= 300 && upstream.status < 400) {
    throw createError({ statusCode: 502, statusMessage: 'Unexpected game service response.' })
  }
  setResponseHeader(event, 'cache-control', 'no-store')
  setResponseHeader(event, 'referrer-policy', 'no-referrer')
  setResponseStatus(event, upstream.status)
  for (const name of forwardedResponseHeaders) {
    const value = upstream.headers[name]
    if (value) setResponseHeader(event, name, value)
  }
  for (const cookie of upstream.headers['set-cookie'] ?? []) appendResponseHeader(event, 'set-cookie', cookie)
  if (upstream.status === 204) return sendNoContent(event)
  if (upstream.status >= 500) {
    setResponseHeader(event, 'content-type', 'application/json')
    return send(event, JSON.stringify({ detail: 'Game service unavailable. Try again shortly.' }))
  }
  return send(event, upstream.content)
})
