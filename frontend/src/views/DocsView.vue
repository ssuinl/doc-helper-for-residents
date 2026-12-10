<script setup>
import { ref, onMounted } from 'vue'
import { t, errText, state } from '../i18n.js'
import { getDeadlines } from '../api.js'
import { docsState, loadDocs, uploadFile, removeFailed } from '../store.js'
import { daysLeftFrom, dueClass, dLabel } from '../utils.js'
import Icon from '../components/Icon.vue'

const STAGES = ['uploaded', 'reading', 'extracting', 'indexing']
const fileInput = ref(null)

// 서류 제목 번역: 목록 API엔 번역 제목이 없어서, 기한 API의 title_translated를 빌려 씀 (API 변경 없음)
const trTitle = ref({})
async function loadTitles() {
  if (state.lang === 'ko') return
  try {
    const rows = await getDeadlines(state.lang)
    trTitle.value = Object.fromEntries(rows.filter((r) => r.title_translated).map((r) => [r.doc_id, r.title_translated]))
  } catch {
    /* 번역 제목이 없으면 한국어 제목만 보여 줌 */
  }
}

onMounted(() => {
  loadDocs()
  loadTitles()
})

function openPicker() {
  fileInput.value.value = ''
  fileInput.value.click()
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
</script>

<template>
  <div>
    <button class="btn primary block upload" @click="openPicker"><Icon name="camera" />{{ t('upload') }}</button>
    <p class="muted hint">{{ t('uploadHint') }}</p>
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
          <button class="btn block" @click="retry(d.doc_id)">{{ t('retry') }}</button>
        </div>

        <!-- 완료 -->
        <router-link v-else :to="`/documents/${d.doc_id}`" class="row doc">
          <div class="main">
            <div class="meta">
              <span class="type">{{ t('docType.' + d.doc_type) }}</span>
              <span v-if="d.due_date" class="badge" :class="dueClass(daysLeftFrom(d.due_date))">
                {{ daysLeftFrom(d.due_date) < 0 ? t('past') : dLabel(daysLeftFrom(d.due_date)) }}
              </span>
            </div>
            <div class="title">{{ trTitle[d.doc_id] || d.title }}</div>
            <div v-if="trTitle[d.doc_id]" class="ko" lang="ko">{{ d.title }}</div>
          </div>
          <Icon name="chevron" :size="18" class="chev" />
        </router-link>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.upload { min-height: 54px; font-size: 17px; }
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
.badge.past { opacity: .6; }
</style>
