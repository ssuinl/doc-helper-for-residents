// 백엔드와 통신하는 유일한 곳. API 형식은 명세서 4장 그대로 (변경 금지).
// 목업 전환: VITE_USE_MOCK=true/false (기본 true). 주소창에 ?mock=0 / ?mock=1 로도 바꿀 수 있음.
import { reactive } from 'vue'
import * as mock from './mocks/mockApi.js'
import { MODELS } from './config.js'

const qs = new URLSearchParams(location.search)
if (qs.has('mock')) localStorage.setItem('useMock', qs.get('mock') === '0' ? 'false' : 'true')
const stored = localStorage.getItem('useMock')

// 기본값: 개발(npm run dev)은 목업, 배포 빌드(npm run build)는 실제 백엔드
const envMock = import.meta.env.VITE_USE_MOCK
export const USE_MOCK = stored != null ? stored === 'true' : envMock != null ? envMock === 'true' : !import.meta.env.PROD
// 개발(npm run dev): 기본 http://localhost:8000 / 배포 빌드: 같은 서버('')에서 API를 부름 (백엔드가 화면도 같이 띄움)
const envBase = import.meta.env.VITE_API_BASE
export const API_BASE = (envBase != null ? envBase : import.meta.env.PROD ? '' : 'http://localhost:8000').replace(/\/$/, '')

// 화면 구석 "호출 표시"용 (영상 가산점). 실제 호출이 진행 중일 때만 켜짐.
export const activity = reactive({ items: [] })
let seq = 0
function track(labels) {
  const id = ++seq
  activity.items.push({ id, labels })
  return () => {
    const i = activity.items.findIndex((x) => x.id === id)
    if (i >= 0) activity.items.splice(i, 1)
  }
}

// 로그인 없이 '내 서류는 나만 보기': 브라우저마다 무작위 ID를 한 번 만들어 저장하고 모든 요청에 붙임
function userId() {
  let id = localStorage.getItem('modak_uid')
  if (!id) {
    id = (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2)).replace(/-/g, '')
    localStorage.setItem('modak_uid', id)
  }
  return id
}

export class ApiError extends Error {
  constructor(code, status) {
    super(code)
    this.code = code
    this.status = status
  }
}

async function request(method, path, { body, form, timeoutMs = 30000 } = {}) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  let res
  try {
    res = await fetch(API_BASE + path, {
      method,
      signal: ctrl.signal,
      headers: { 'X-User-Id': userId(), ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : form,
    })
  } catch {
    throw new ApiError('NETWORK', 0)
  } finally {
    clearTimeout(timer)
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    /* 본문 없음 */
  }
  if (!res.ok) {
    // 명세서 4.7: {"error": {"code", "message"}} — message는 화면에 쓰지 않음
    const code = data?.error?.code || (res.status === 400 ? 'EMPTY_QUESTION' : 'NETWORK')
    throw new ApiError(code, res.status)
  }
  return data
}

async function call(labels, realFn, mockFn) {
  const done = track(labels)
  try {
    return USE_MOCK ? await mockFn() : await realFn()
  } finally {
    done()
  }
}

// GET /documents
export const getDocuments = (lang) =>
  USE_MOCK ? mock.getDocuments() : request('GET', lang ? `/documents?lang=${encodeURIComponent(lang)}` : '/documents')

// POST /documents (multipart, file 필드) → 202 {doc_id, status, stage}
export function postDocument(file) {
  const form = new FormData()
  form.append('file', file)
  return call([`Qwen API · ${MODELS.vision}`], () => request('POST', '/documents', { form, timeoutMs: 120000 }), () => mock.postDocument(file))
}

// GET /documents/{doc_id}
export const getDocument = (docId) =>
  USE_MOCK ? mock.getDocument(docId) : request('GET', `/documents/${encodeURIComponent(docId)}`)

// POST /ask {question, lang, doc_id?}
export function ask(payload) {
  return call(['AutoRAG', `Qwen API · ${MODELS.translate}`, `Qwen API · ${MODELS.answer}`], () => request('POST', '/ask', { body: payload, timeoutMs: 60000 }), () => mock.ask(payload))
}

// POST /ask/agent — /ask와 같은 요청·응답, 실제 75~110초 (백엔드 제한 180초, 화면은 190초에 끊음)
export function askAgent(payload) {
  return call(['AutoRAG Agent', `Qwen API · ${MODELS.agent}`, `Qwen API · ${MODELS.answer}`], () => request('POST', '/ask/agent', { body: payload, timeoutMs: 190000 }), () => mock.askAgent(payload))
}

// GET /deadlines?lang=
export const getDeadlines = (lang) =>
  USE_MOCK ? mock.getDeadlines(lang) : request('GET', `/deadlines?lang=${encodeURIComponent(lang)}`)
