<script setup>
import { ref, computed, onMounted } from 'vue'
import { t, errText, state, uiLang } from '../i18n.js'
import { getDeadlines } from '../api.js'
import { dueClass, dLabel, fmtNum } from '../utils.js'

const rows = ref([])
const loading = ref(true)
const errorCode = ref(null)

onMounted(async () => {
  try {
    rows.value = await getDeadlines(state.lang)
  } catch (e) {
    errorCode.value = e.code || 'NETWORK'
  } finally {
    loading.value = false
  }
})

// 서버가 임박순으로 줌. 이번 주 / 한 달 안 / 나중에로 묶고, 지난 것은 접어 둠
const groups = computed(() => [
  { key: 'gWeek', items: rows.value.filter((r) => r.days_left >= 0 && r.days_left <= 7) },
  { key: 'gMonth', items: rows.value.filter((r) => r.days_left > 7 && r.days_left <= 31) },
  { key: 'gLater', items: rows.value.filter((r) => r.days_left > 31) },
].filter((g) => g.items.length))
const past = computed(() => rows.value.filter((r) => r.days_left < 0))
const showPast = ref(false)
// 12/10처럼 분수로 보이지 않게: 월은 글자로 작게, 일은 크게
const EN_MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const monthLabel = (m) => ({ ko: `${m}월`, zh: `${m}月`, vi: `Th ${m}` }[uiLang.value] || EN_MON[m - 1])
const md = (d) => {
  const [, m, day] = d.split('-').map(Number)
  return { m: monthLabel(m), d: day }
}
</script>

<template>
  <div>
    <div v-if="loading" class="spinner"></div>
    <p v-else-if="errorCode" class="err">{{ errText(errorCode) }}</p>
    <p v-else-if="!rows.length" class="muted empty">{{ t('noDeadlines') }}</p>

    <template v-for="g in [...groups, ...(showPast ? [{ key: 'past', items: past }] : [])]" :key="g.key">
    <p v-if="g.key !== 'past'" class="section-label">{{ t(g.key) }}</p>
    <div class="list">
      <router-link v-for="r in g.items" :key="r.doc_id" :to="`/documents/${r.doc_id}`" class="row" :class="dueClass(r.days_left)">
        <div class="date">
          <span class="m">{{ md(r.due_date).m }}</span><span class="d">{{ md(r.due_date).d }}</span>
        </div>
        <div class="mid">
          <div class="tt">{{ r.title_translated || r.title }}</div>
          <div v-if="r.title_translated && r.title_translated !== r.title" class="ko" lang="ko">{{ r.title }}</div>
        </div>
        <div class="right">
          <span class="badge" :class="dueClass(r.days_left)">{{ dLabel(r.days_left) }}</span>
          <div v-if="r.amount != null" class="amt">{{ fmtNum(r.amount) }}<small> {{ t('won') }}</small></div>
        </div>
      </router-link>
    </div>
    </template>

    <button v-if="past.length" class="fold" :aria-expanded="showPast" @click="showPast = !showPast">
      {{ t('gPast', { n: past.length }) }}
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" :class="{ open: showPast }" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
    </button>
  </div>
</template>

<style scoped>
.fold {
  display: flex; align-items: center; justify-content: center; gap: 6px; width: 100%; min-height: 44px; margin-top: 12px;
  background: none; border: none; color: var(--sub); font-size: 14px; font-weight: 500;
}
.fold svg { transition: transform .2s var(--ease); }
.fold svg.open { transform: rotate(180deg); }
.empty { text-align: center; margin-top: 40px; }
.list { display: flex; flex-direction: column; background: var(--surface); border-radius: var(--r); overflow: hidden; margin-top: 6px; }
.list:empty { display: none; }
.row {
  display: flex; align-items: center; gap: 12px; padding: 14px 14px 14px 10px;
  min-height: 72px; transition: background .15s;
}
.row + .row { border-top: 1px solid var(--line); }
.row:hover { background: #f6f7f9; }
.row:active { background: var(--accent-soft); }
.row.past { opacity: .45; }
.date { width: 48px; flex: none; display: flex; flex-direction: column; align-items: center; line-height: 1.1; }
.date .m { font-size: 12px; color: var(--sub); font-weight: 600; }
.date .d { font-size: 26px; font-weight: 600; letter-spacing: -0.03em; font-family: 'Instrument Sans', sans-serif; }
.row.red .date .d { color: var(--stamp); }
.row.orange .date .d { color: var(--orange); }
.mid { flex: 1; min-width: 0; }
.tt { font-weight: 700; font-size: 15px; line-height: 1.35; }
.ko { font-size: 12px; color: var(--sub); margin-top: 2px; }
.right { text-align: right; flex: none; }
.amt { font-weight: 700; margin-top: 4px; font-size: 15px; font-variant-numeric: tabular-nums; letter-spacing: 0; white-space: nowrap; }
.amt small { font-weight: 500; color: var(--sub); font-size: 12px; margin-left: 2px; }
</style>
