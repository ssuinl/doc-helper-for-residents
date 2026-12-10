<script setup>
import { computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { t, errText, state } from '../i18n.js'
import { askState, submitAsk, submitAgent, agentState } from '../store.js'
import { stripeFor } from '../utils.js'
import Icon from '../components/Icon.vue'

const route = useRoute()
const router = useRouter()

// 시연 질문 (eval-data/demo_questions.csv)
const EXAMPLES = {
  vi: ['Tiền nước tháng này phải đóng trước ngày nào?', 'Tôi có được nuôi chó trong nhà không?', 'Muốn đổi lịch hẹn khám bệnh thì phải làm sao?', 'Con tôi được nghỉ đông từ ngày nào?'],
  ne: ['यस महिनाको पानीको बिल कहिलेसम्म तिर्नुपर्छ?'],
  uz: ["Bu oyning suv pulini qachongacha to'lashim kerak?"],
  ko: ['이번 달 물값 언제까지 내?', '집에서 강아지 키워도 돼?'],
  en: ['When is my water bill due this month?', 'Can I keep a dog at home?'],
  zh: ['这个月的水费什么时候之前要交？', '家里可以养狗吗？'],
}
const examples = computed(() => EXAMPLES[state.lang] || [])

function syncDoc() {
  if (route.query.doc_id) {
    askState.docId = String(route.query.doc_id)
    askState.docTitle = route.query.title ? String(route.query.title) : ''
  }
}
onMounted(syncDoc)
watch(() => route.query.doc_id, syncDoc)

function clearDoc() {
  askState.docId = null
  askState.docTitle = ''
  router.replace('/ask')
}

const busy = computed(() => askState.loading || askState.agentLoading)
const send = () => !busy.value && submitAsk(state.lang)
function useExample(q) {
  askState.question = q
  send()
}

const cits = computed(() => askState.result?.citations || [])
const docIds = computed(() => cits.value.map((c) => c.doc_id))
const docCount = computed(() => new Set(docIds.value).size)

function openCitation(c, i) {
  // 같은 서류의 인용 위치를 모두 넘기고, 누른 것만 진하게 (API 변경 없이 주소로 전달)
  const same = cits.value.map((x, j) => ({ x, j })).filter(({ x }) => x.doc_id === c.doc_id)
  const hl = same.map(({ x }) => `${x.start}-${x.end}`).join(',')
  const sel = same.findIndex(({ j }) => j === i)
  router.push({ path: `/documents/${c.doc_id}`, query: { hl, sel } })
}
</script>

<template>
  <div class="ask">
    <div v-if="askState.docId" class="scope">
      <span>{{ t('aboutDoc') }}<b v-if="askState.docTitle">: {{ askState.docTitle }}</b></span>
      <button class="link" @click="clearDoc">{{ t('clearDoc') }}</button>
    </div>

    <form class="input" @submit.prevent="send">
      <textarea v-model="askState.question" rows="3" :placeholder="t('askPlaceholder')" @keydown.enter.exact.prevent="send"></textarea>
      <button class="btn primary" type="submit" :disabled="busy || !askState.question.trim()">{{ t('send') }}</button>
    </form>

    <div v-if="examples.length && !askState.result && !busy" class="examples">
      <p class="muted">{{ t('examples') }}</p>
      <button v-for="q in examples" :key="q" class="ex" @click="useExample(q)">{{ q }}</button>
    </div>

    <p v-if="askState.errorCode" class="err">{{ errText(askState.errorCode) }}</p>

    <div v-if="askState.loading" class="waiting">
      <div class="spinner"></div><span>{{ t('searching') }}</span>
    </div>

    <template v-if="askState.result && !askState.agentLoading">
      <!-- 답변 카드 -->
      <div class="card answer" :class="{ nf: askState.result.not_found }">
        <div class="tags">
          <span v-if="askState.result.not_found" class="badge nf-tag">{{ t('notFound') }}</span>
          <span v-else-if="docCount > 1" class="badge">{{ t('docsCount', { n: docCount }) }}</span>
          <span v-if="askState.viaAgent" class="badge agent">{{ t('agentBadge') }}</span>
        </div>
        <p class="answer-text">{{ askState.result.answer }}</p>
        <p v-if="askState.result.not_found" class="muted">{{ t('notFoundHint') }}</p>
        <p v-else-if="cits.length" class="srcline">
          {{ t('sources', { n: cits.length }) }}
          <span v-for="(c, i) in cits" :key="i" class="srcnum">{{ i + 1 }}</span>
        </p>
      </div>

      <!-- 근거 카드 (근거 없음이면 숨김) -->
      <template v-if="!askState.result.not_found">
        <button v-for="(c, i) in cits" :key="i" class="card cite" :style="{ borderLeftColor: stripeFor(docIds, c.doc_id) }" @click="openCitation(c, i)">
          <div class="cite-title"><span class="srcnum">{{ i + 1 }}</span>{{ c.title }}</div>
          <div class="quote"><span class="mark">{{ c.quote }}</span></div>
          <div class="go">{{ t('viewOriginal') }}</div>
        </button>
      </template>
    </template>

    <!-- 근거 없음 → Agent로 더 찾아보기 (화면 폭 가득) -->
    <button v-if="agentState.on && askState.result?.not_found && !askState.agentTried && !askState.agentLoading" class="agent-btn" @click="submitAgent">
      <Icon name="search" :size="20" />{{ t('agentBtn') }}
    </button>

    <!-- 답이 있어도 더 깊이 찾아볼 수 있게: 작은 글자 버튼 (5-1 대안) -->
    <button v-if="agentState.on && askState.result && !askState.result.not_found && !askState.agentTried && !askState.agentLoading" class="agent-link" @click="submitAgent">
      <Icon name="search" :size="16" />{{ t('agentBtn') }}
    </button>

    <div v-if="askState.agentLoading" class="agent-wait">
      <div class="spinner big"></div>
      <p>{{ t('agentWait') }}</p>
    </div>

    <p class="disclaimer">{{ t('disclaimer') }}</p>
  </div>
</template>

<style scoped>
.ask { display: flex; flex-direction: column; gap: 12px; }
.scope {
  display: flex; justify-content: space-between; align-items: center; gap: 8px;
  background: var(--accent-soft); color: var(--accent); border-radius: var(--r-s); padding: 6px 12px; font-size: 14px;
}
.link { background: none; border: none; color: var(--blue); font-size: 13px; white-space: nowrap; min-height: 36px; }
.input { display: flex; flex-direction: column; gap: 8px; }
textarea {
  width: 100%; font: inherit; font-size: 16px; padding: 14px; border-radius: var(--r);
  border: 1.5px solid transparent; background: var(--surface); resize: none; transition: border-color .15s;
}
textarea:focus { outline: none; border-color: var(--accent); }
.examples { display: flex; flex-direction: column; background: var(--surface); border-radius: var(--r); overflow: hidden; }
.examples p { margin: 12px 16px 4px; font-size: 13px; font-weight: 600; }
.ex {
  text-align: left; background: none; border: none; border-top: 1px solid var(--line);
  padding: 12px 16px; font-size: 15px; min-height: 48px; transition: background .15s;
}
.examples p + .ex { border-top: none; }
.ex:hover { background: #f6f7f9; }
.ex:active { background: var(--accent-soft); }
.waiting { display: flex; gap: 10px; align-items: center; color: var(--sub); }
.answer-text { font-size: 17px; margin: 6px 0; white-space: pre-wrap; }
.tags { display: flex; gap: 6px; flex-wrap: wrap; }
.answer { padding: 18px 16px; }
.nf-tag {
  background: none; color: var(--stamp); border: 1.5px solid var(--stamp); border-radius: 3px;
  font-weight: 800; transform: rotate(-2deg); padding: 1px 8px;
}
.badge.agent { background: none; border: 1px solid var(--ink); color: var(--ink); }
.cite {
  text-align: left; width: 100%; border: none; border-left: 4px solid var(--stripe-1); font-size: 15px; background: var(--paper);
  transition: transform .15s var(--ease), box-shadow .15s;
}
.cite:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(11, 12, 14, .07); }
.cite:active { transform: none; }
.cite-title { font-size: 13px; color: var(--sub); font-weight: 600; display: flex; align-items: center; gap: 6px; }
.srcline { display: flex; align-items: center; gap: 4px; margin: 10px 0 0; font-size: 13px; color: var(--sub); font-weight: 500; }
.srcnum {
  display: inline-grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; flex: none;
  background: var(--accent); color: #fff; font-family: var(--mono); font-size: 11px; font-weight: 500;
}
.quote { margin: 6px 0; line-height: 1.7; }
.go { color: var(--accent); font-size: 14px; font-weight: 600; }
.agent-btn {
  width: 100%; min-height: 56px; border-radius: var(--r); border: none;
  display: flex; align-items: center; justify-content: center; gap: 10px;
  background: var(--ink); color: #fff; font-size: 17px; font-weight: 600;
  transition: transform .12s var(--ease), background .15s;
}
.agent-btn:hover { background: #22252b; }
.agent-btn:active { transform: scale(.98); }
.agent-link {
  display: flex; align-items: center; justify-content: center; gap: 6px; width: 100%; min-height: 44px; margin-top: 4px;
  background: none; border: none; color: var(--sub); font-size: 14px; font-weight: 600;
  text-decoration: underline; text-underline-offset: 3px; text-decoration-color: var(--surface-2);
}
.agent-link:hover { color: var(--ink); }
.agent-wait {
  display: flex; flex-direction: column; align-items: center; gap: 12px; text-align: center;
  padding: 28px 16px; background: var(--surface); border-radius: var(--r); font-weight: 600;
}
.agent-wait p { margin: 0; }
.spinner.big { width: 30px; height: 30px; border-width: 3px; }
.disclaimer { font-size: 12px; color: var(--sub); text-align: center; margin-top: 8px; }
</style>
