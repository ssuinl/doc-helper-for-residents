<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { t, errText } from '../i18n.js'
import { getDocument } from '../api.js'
import { askState } from '../store.js'
import { fmtNum } from '../utils.js'

const route = useRoute()
const router = useRouter()
const doc = ref(null)
const errorCode = ref(null)
const loading = ref(true)
let pollTimer = null

async function load() {
  clearTimeout(pollTimer)
  loading.value = true
  errorCode.value = null
  try {
    const d = await getDocument(route.params.id)
    doc.value = d
    if (d.status === 'processing') pollTimer = setTimeout(load, 2000)
  } catch (e) {
    errorCode.value = e.code || 'NETWORK'
  } finally {
    loading.value = false
  }
}
watch(() => route.params.id, load, { immediate: true })

// 하이라이트 구간: 주소의 hl=start-end,start-end / sel=선택 번호
// start·end가 원문과 안 맞으면(공백 정규화 차이 등) 인용문으로 위치를 다시 찾음
// 질문에서 오지 않고 바로 열었을 때: 기한·금액이 적힌 원문 줄을 연하게 칠해 둠 (fields 값으로 원문에서 찾음)
const autoRanges = computed(() => {
  const text = doc.value?.text
  const f = doc.value?.fields
  if (!text || !f) return []
  const out = []
  const find = (needle) => {
    if (!needle) return
    const k = text.indexOf(needle)
    if (k < 0) return
    const ls = text.lastIndexOf(String.fromCharCode(10), k) + 1
    let le = text.indexOf(String.fromCharCode(10), k)
    if (le < 0) le = text.length
    if (!out.some((r) => r.s === ls)) out.push({ s: ls, e: le, i: -1 })
  }
  if (f.due_date) {
    const [y, m, d] = f.due_date.split('-').map(Number)
    find(`${y}년 ${m}월 ${d}일`)
  }
  if (f.amount != null) find(`${f.amount.toLocaleString('ko-KR')}원`)
  return out
})

const ranges = computed(() => {
  const text = doc.value?.text
  if (!text) return []
  if (!route.query.hl) return autoRanges.value
  const quotes = (askState.result?.citations || []).filter((c) => c.doc_id === route.params.id).map((c) => c.quote)
  return String(route.query.hl).split(',').map((p, i) => {
    let [s, e] = p.split('-').map(Number)
    const q = quotes[i]
    if (q && text.slice(s, e) !== q) {
      const k = text.indexOf(q)
      if (k >= 0) [s, e] = [k, k + q.length]
    }
    return { s, e, i }
  }).filter((r) => Number.isFinite(r.s) && Number.isFinite(r.e) && r.s >= 0 && r.e <= text.length && r.s < r.e)
})
const sel = computed(() => Number(route.query.sel ?? 0))

const segments = computed(() => {
  const text = doc.value?.text || ''
  const rs = [...ranges.value].sort((a, b) => a.s - b.s)
  const out = []
  let pos = 0
  for (const r of rs) {
    if (r.s < pos) continue // 겹치는 구간은 건너뜀
    if (r.s > pos) out.push({ text: text.slice(pos, r.s) })
    out.push({ text: text.slice(r.s, r.e), mark: true, strong: r.i === sel.value, mint: r.i === -1 })
    pos = r.e
  }
  if (pos < text.length) out.push({ text: text.slice(pos) })
  return out
})

const body = ref(null)
watch(segments, async () => {
  if (!route.query.hl) return
  await nextTick()
  const el = body.value?.querySelector('.mark.strong') || body.value?.querySelector('.mark')
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
})

const f = computed(() => doc.value?.fields || {})
// 백엔드가 등록번호·카드번호 등을 ●로 가려 저장함 → 몇 곳을 가렸는지 알려 줌
const masked = computed(() => ((doc.value?.text || '').match(/●+/g) || []).length)
function askAbout() {
  router.push({ path: '/ask', query: { doc_id: doc.value.doc_id, title: doc.value.title } })
}
</script>

<template>
  <div>
    <button class="back" @click="router.back()">{{ t('back') }}</button>

    <p v-if="errorCode" class="err">{{ errText(errorCode) }}</p>
    <div v-else-if="loading && !doc" class="spinner"></div>

    <template v-else-if="doc">
      <div v-if="doc.status === 'processing'" class="card proc">
        <div class="spinner"></div> {{ t('stage.' + (doc.stage || 'uploaded')) }}
      </div>
      <p v-else-if="doc.status === 'failed'" class="err">{{ errText(doc.error?.code || 'OCR_FAILED') }}</p>

      <template v-else>
        <div class="head">
          <span class="badge">{{ t('docType.' + doc.doc_type) }}</span>
          <h2>{{ doc.title }}</h2>
          <div class="meta muted">
            <span v-if="doc.issuer">{{ t('issuer') }}: {{ doc.issuer }}</span>
            <span v-if="doc.received_at">{{ t('received') }}: {{ doc.received_at }}</span>
          </div>
        </div>

        <p v-if="masked" class="masked">{{ t('maskedNote', { n: masked }) }}</p>
        <div v-if="f.due_date || f.amount != null || f.method" class="fields">
          <div v-if="f.due_date"><span>{{ t('dueDate') }}</span><b class="mint-val">{{ f.due_date }}</b></div>
          <div v-if="f.amount != null"><span>{{ t('amount') }}</span><b class="mint-val">{{ fmtNum(f.amount) }} {{ t('won') }}</b></div>
          <div v-if="f.method"><span>{{ t('method') }}</span><b>{{ f.method }}</b></div>
        </div>

        <p class="label muted">{{ t('originalKo') }}</p>
        <div ref="body" class="paper" lang="ko"><template v-for="(seg, i) in segments" :key="i"><span v-if="seg.mark" class="mark" :class="{ strong: seg.strong, mint: seg.mint }">{{ seg.text }}</span><template v-else>{{ seg.text }}</template></template></div>

        <button class="btn primary block ask-btn" @click="askAbout">{{ t('askAboutDoc') }}</button>
      </template>
    </template>
  </div>
</template>

<style scoped>
.back { background: none; border: none; color: var(--accent); padding: 0; min-height: 44px; font-size: 15px; font-weight: 500; }
.head h2 { font-size: 19px; margin: 6px 0 4px; line-height: 1.4; }
.meta { display: flex; flex-direction: column; font-size: 13px; }
.masked { margin: 10px 0 0; padding: 8px 12px; border-radius: var(--r-s); background: var(--accent-soft); color: var(--accent); font-size: 14px; font-weight: 600; }
.fields {
  margin: 14px 0; background: var(--surface); border-radius: var(--r); padding: 12px 16px;
  display: flex; flex-direction: column; gap: 4px;
}
.fields div { display: flex; justify-content: space-between; gap: 12px; font-size: 15px; }
.fields span { color: var(--sub); white-space: nowrap; }
.fields b { text-align: right; }
.mint-val { background: var(--mint); padding: 0 4px; border-radius: 3px; }
.label { margin: 14px 0 6px; font-size: 13px; }
.paper {
  white-space: pre-wrap; word-break: keep-all; overflow-wrap: anywhere;
  font-size: 15.5px; line-height: 1.85;
  background: var(--paper); border-radius: var(--r); padding: 18px 16px; box-shadow: 0 1px 0 var(--surface-2);
}
.ask-btn { margin-top: 16px; }
.proc { display: flex; gap: 10px; align-items: center; }
</style>
