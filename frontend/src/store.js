// 화면을 옮겨 다녀도 유지되는 상태 (질문·답변, 등록 중인 서류)
import { reactive } from 'vue'
import * as api from './api.js'
import { state as langState } from './i18n.js'

export const askState = reactive({
  question: '',
  docId: null, // ④에서 "이 서류에 대해 묻기"로 들어온 경우
  docTitle: '',
  loading: false,
  agentLoading: false,
  result: null, // {answer, not_found, citations}
  viaAgent: false,
  agentTried: false,
  errorCode: null,
  lastPayload: null,
})

export async function submitAsk(lang) {
  const q = askState.question.trim()
  if (!q) {
    askState.errorCode = 'EMPTY_QUESTION'
    return
  }
  const payload = { question: q, lang }
  if (askState.docId) payload.doc_id = askState.docId
  Object.assign(askState, { loading: true, result: null, errorCode: null, viaAgent: false, agentTried: false, lastPayload: payload })
  try {
    askState.result = await api.ask(payload)
  } catch (e) {
    askState.errorCode = e.code || 'NETWORK'
  } finally {
    askState.loading = false
  }
}

import { AGENT_ENABLED } from './config.js'
// 빌드 설정으로 꺼졌거나, 서버가 503 AGENT_DISABLED를 주면 버튼을 숨김
export const agentState = reactive({ on: AGENT_ENABLED })

export async function submitAgent() {
  if (!askState.lastPayload) return
  Object.assign(askState, { agentLoading: true, errorCode: null, agentTried: true })
  try {
    askState.result = await api.askAgent(askState.lastPayload)
    askState.viaAgent = true
  } catch (e) {
    askState.errorCode = e.code || 'NETWORK'
    if (e.code === 'AGENT_DISABLED') agentState.on = false
  } finally {
    askState.agentLoading = false
  }
}

// ---------- 서류 등록 진행 (2초 간격 조회, 명세서 4.3) ----------
export const docsState = reactive({
  list: [],
  loaded: false,
  loadError: null,
  uploadError: null,
  failed: {}, // doc_id → error.code
})

const polling = new Set()

export async function loadDocs() {
  try {
    docsState.list = await api.getDocuments(langState.lang) // 번역 제목(title_translated)을 같이 받음
    docsState.loadError = null
    for (const d of docsState.list) if (d.status === 'processing') poll(d.doc_id)
  } catch (e) {
    docsState.loadError = e.code || 'NETWORK'
  } finally {
    docsState.loaded = true
  }
}

function upsert(item) {
  const i = docsState.list.findIndex((d) => d.doc_id === item.doc_id)
  if (i >= 0) docsState.list[i] = { ...docsState.list[i], ...item }
  else docsState.list.unshift(item)
}

function poll(docId) {
  if (polling.has(docId)) return
  polling.add(docId)
  const tick = async () => {
    try {
      const d = await api.getDocument(docId)
      if (d.status === 'processing') {
        upsert({ doc_id: docId, status: 'processing', stage: d.stage })
      } else if (d.status === 'failed') {
        docsState.failed[docId] = d.error?.code || 'OCR_FAILED'
        upsert({ doc_id: docId, status: 'failed', stage: null })
        polling.delete(docId)
        return
      } else {
        upsert({ doc_id: docId, status: 'done', stage: null, title: d.title, doc_type: d.doc_type, due_date: d.fields?.due_date ?? null })
        polling.delete(docId)
        return
      }
    } catch {
      /* 일시적인 연결 문제는 다음 조회에서 다시 시도 */
    }
    setTimeout(tick, 2000)
  }
  setTimeout(tick, 2000)
}

export async function uploadFile(file) {
  docsState.uploadError = null
  const ext = (file.name.split('.').pop() || '').toLowerCase()
  if (!['jpg', 'jpeg', 'png', 'md', 'txt'].includes(ext)) {
    docsState.uploadError = 'UNSUPPORTED_FILE'
    return
  }
  try {
    const r = await api.postDocument(file)
    if (r.status === 'done') {
      // 명세서 4.8 대체 방안(동기 처리)일 때: 완료 응답이 바로 옴
      upsert({ doc_id: r.doc_id, status: 'done', stage: null, title: r.title, doc_type: r.doc_type, due_date: r.fields?.due_date ?? null })
    } else if (r.status === 'failed') {
      docsState.failed[r.doc_id] = r.error?.code || 'OCR_FAILED'
      upsert({ doc_id: r.doc_id, status: 'failed', stage: null })
    } else {
      upsert({ doc_id: r.doc_id, title: null, doc_type: null, due_date: null, status: 'processing', stage: r.stage || 'uploaded' })
      poll(r.doc_id)
    }
  } catch (e) {
    docsState.uploadError = e.code || 'NETWORK'
  }
}

export function removeFailed(docId) {
  docsState.list = docsState.list.filter((d) => d.doc_id !== docId)
  delete docsState.failed[docId]
}
