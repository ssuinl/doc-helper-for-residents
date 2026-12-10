<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { t, errText, state } from '../i18n.js'
import { getDeadlines } from '../api.js'
import { docsState, loadDocs, uploadFile, removeFailed, askState, submitAsk } from '../store.js'
import { daysLeftFrom, dueClass, dLabel } from '../utils.js'
import Icon from '../components/Icon.vue'

const STAGES = ['uploaded', 'reading', 'extracting', 'indexing']
const fileInput = ref(null)

// 서류 제목 번역: 목록 API엔 번역 제목이 없어서, 기한 API의 title_translated를 빌려 씀 (API 변경 없음)
const trTitle = ref({})
const deadlines = ref([])
async function loadTitles() {
  try {
    const rows = await getDeadlines(state.lang)
    deadlines.value = rows
    if (state.lang === 'ko') return
    trTitle.value = Object.fromEntries(rows.filter((r) => r.title_translated).map((r) => [r.doc_id, r.title_translated]))
  } catch {
    /* 번역 제목이 없으면 한국어 제목만 보여 줌 */
  }
}

onMounted(() => {
  loadDocs()
  loadTitles()
})

// 외부 전송 안내: 처음 한 번 동의받고 브라우저에 기억
const consented = ref(localStorage.getItem('modak_consent') === '1')
const askConsent = ref(false)
function openPicker() {
  if (!consented.value) {
    askConsent.value = true
    return
  }
  fileInput.value.value = ''
  fileInput.value.click()
}
function agree() {
  localStorage.setItem('modak_consent', '1')
  consented.value = true
  askConsent.value = false
  openPicker()
}
async function onFile(e) {
  const f = e.target.files?.[0]
  if (f) await uploadFile(f)
}
function retry(docId) {
  removeFailed(docId)
  openPicker()
}
const stageIdx = (s) => Math.max(0, STAGES.indexOf(s))

// 이번 주(7일 안)에 낼 것 요약
const thisWeek = computed(() => deadlines.value.filter((r) => r.days_left >= 0 && r.days_left <= 7))

// 여기서 바로 묻기: 질문하기 화면으로 넘기며 전송
const router = useRouter()
const quickQ = ref('')
function quickAsk() {
  const q = quickQ.value.trim()
  if (!q) return
  askState.question = q
  askState.docId = null
  askState.docTitle = ''
  quickQ.value = ''
  router.push('/ask')
  submitAsk(state.lang)
}
</script>

<template>
  <div>
    <form class="quick" @submit.prevent="quickAsk">
      <Icon name="ask" :size="20" class="qi" />
      <input v-model="quickQ" :placeholder="t('askPlaceholder')" :aria-label="t('tabAsk')" enterkeyhint="send" />
      <button v-if="quickQ.trim()" class="qsend" type="submit">{{ t('send') }}</button>
    </form>

    <router-link v-if="deadlines.length" to="/deadlines" class="week" :class="{ calm: !thisWeek.length }">
      <Icon name="calendar" :size="20" />
      <span class="wt">{{ thisWeek.length ? t('dueThisWeek', { n: thisWeek.length }) : t('nothingThisWeek') }}</span>
      <span v-if="thisWeek.length" class="wsum">{{ thisWeek.map((r) => dLabel(r.days_left)).join(' · ') }}</span>
      <Icon name="chevron" :size="16" class="chev" />
    </router-link>

    <button class="btn primary block upload" @click="openPicker"><Icon name="camera" />{{ t('upload') }}</button>
    <div v-if="askConsent" class="consent" role="dialog" aria-labelledby="consent-title">
      <p id="consent-title" class="ct">{{ t('consentTitle') }}</p>
      <p>{{ t('consentBody') }}</p>
      <p class="muted">{{ t('consentKeep') }}</p>
      <div class="cbtns">
        <button class="btn" @click="askConsent = false">{{ t('consentNo') }}</button>
        <button class="btn primary" @click="agree">{{ t('consentOk') }}</button>
      </div>
    </div>
    <p v-else class="muted hint">{{ t('uploadHint') }}</p>
    <input ref="fileInput" type="file" accept=".jpg,.jpeg,.png,.md,.txt,image/jpeg,image/png,text/plain,text/markdown" hidden @change="onFile" />
    <p v-if="docsState.uploadError" class="err">{{ errText(docsState.uploadError) }}</p>
    <p v-if="docsState.loadError" class="err">{{ errText(docsState.loadError) }}</p>

    <p v-if="docsState.loaded && !docsState.list.length && !docsState.loadError" class="muted empty">{{ t('noDocs') }}</p>

    <ul v-if="docsState.list.length" class="list">
      <li v-for="d in docsState.list" :key="d.doc_id">
        <!-- 처리 중 -->
        <div v-if="d.status === 'processing'" class="row proc">
          <div class="proc-head">
            <div class="spinner"></div>
            <strong>{{ t('stage.' + (d.stage || 'uploaded')) }}</strong>
            <span class="muted step">{{ stageIdx(d.stage) + 1 }} / 4</span>
          </div>
          <div class="bar">
            <span v-for="(s, i) in STAGES" :key="s" :class="{ done: i < stageIdx(d.stage), now: i === stageIdx(d.stage) }"></span>
          </div>
        </div>

        <!-- 실패 -->
        <div v-else-if="d.status === 'failed'" class="row failed">
          <p class="err">{{ errText(docsState.failed[d.doc_id] || 'OCR_FAILED') }}</p>
          <p class="muted tip">{{ t('ocrTip') }}</p>
          <button class="btn block" @click="retry(d.doc_id)">{{ t('retry') }}</button>
        </div>

        <!-- 완료 -->
        <router-link v-else :to="`/documents/${d.doc_id}`" class="row doc">
          <div class="main">
            <div class="meta">
              <span class="type">{{ t('docType.' + d.doc_type) }}</span>
              <span v-if="d.due_date" class="badge" :class="dueClass(daysLeftFrom(d.due_date))">
                {{ dLabel(daysLeftFrom(d.due_date)) }}
              </span>
            </div>
            <div class="title">{{ trTitle[d.doc_id] || d.title_translated || d.title }}</div>
            <div v-if="trTitle[d.doc_id] || d.title_translated" class="ko" lang="ko">{{ d.title }}</div>
          </div>
          <Icon name="chevron" :size="18" class="chev" />
        </router-link>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.quick {
  display: flex; align-items: center; gap: 8px; background: var(--surface); border-radius: var(--r);
  padding: 0 6px 0 14px; min-height: 52px; margin-bottom: 10px; border: 1.5px solid transparent; transition: border-color .15s;
}
.quick:focus-within { border-color: var(--accent); }
.qi { color: var(--faint); flex: none; }
.quick input { flex: 1; min-width: 0; border: none; outline: none; font: inherit; font-size: 16px; background: none; min-height: 48px; }
.qsend { border: none; background: var(--accent); color: #fff; border-radius: var(--r-s); min-height: 40px; padding: 0 14px; font-weight: 600; }
.week {
  display: flex; align-items: center; gap: 10px; background: #fde8e7; color: var(--stamp);
  border-radius: var(--r); padding: 12px 14px; margin-bottom: 10px; min-height: 52px; font-weight: 600;
  transition: transform .15s var(--ease);
}
.week:hover { transform: translateY(-2px); }
.week.calm { background: var(--surface); color: var(--sub); font-weight: 500; }
.wt { flex: none; }
.wsum { flex: 1; text-align: right; font-size: 12px; font-weight: 700; }
.week .chev { flex: none; }
.tip { margin: 0 0 10px; font-size: 13px; }
.upload { min-height: 54px; font-size: 17px; }
.consent { background: var(--surface); border-radius: var(--r); padding: 16px; margin: 10px 0 4px; box-shadow: 0 0 0 1.5px var(--accent); }
.consent p { margin: 0 0 8px; font-size: 15px; line-height: 1.5; }
.consent .ct { font-weight: 700; }
.consent .muted { font-size: 13px; }
.cbtns { display: grid; grid-template-columns: 1fr 2fr; gap: 8px; margin-top: 12px; }
.cbtns .btn:not(.primary) { background: var(--bg); }
.hint { margin: 6px 0 10px; font-size: 13px; text-align: center; }
.empty { text-align: center; margin-top: 40px; }
.list { list-style: none; margin: 6px 0 0; padding: 0; background: var(--surface); border-radius: var(--r); overflow: hidden; }
.list li + li { border-top: 1px solid var(--line); }
.row { display: block; padding: 14px 16px; }
.doc { display: flex; align-items: center; gap: 10px; transition: background .15s; }
.doc:hover { background: #f6f7f9; }
.doc:active { background: var(--accent-soft); }
.doc:hover .chev { transform: translateX(2px); }
.main { flex: 1; min-width: 0; }
.meta { display: flex; align-items: center; gap: 8px; }
.type { font-size: 12.5px; color: var(--sub); }
.title { font-weight: 700; margin: 3px 0 0; line-height: 1.4; }
.ko { font-size: 12.5px; color: var(--sub); margin-top: 2px; }
.chev { color: var(--faint); flex: none; transition: transform .15s var(--ease); }
.proc { background: #fffcea; }
.proc-head { display: flex; align-items: center; gap: 10px; }
.step { margin-left: auto; }
.bar { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-top: 12px; }
.bar span { height: 4px; border-radius: 2px; background: #e6e8eb; }
.bar span.done { background: var(--ink); }
.bar span.now { background: var(--marker-strong); animation: pulse 1s infinite; }
@keyframes pulse { 50% { opacity: .5; } }
.failed { border-left: 4px solid var(--stamp); background: #fff8f7; }
.badge.past { color: #6b717b; }
</style>
