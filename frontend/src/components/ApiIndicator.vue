<script setup>
// 화면 구석의 호출 표시: 실제로 백엔드를 부르는 동안에만 보임 (Qwen API / AutoRAG Agent)
import { computed } from 'vue'
import { activity } from '../api.js'
import { docsState } from '../store.js'
import { MODELS } from '../config.js'

// 서류 등록 단계별로 서버가 부르는 것 (명세서 4.3)
const STAGE_LABEL = { reading: `Qwen API · ${MODELS.vision}`, extracting: `Qwen API · ${MODELS.answer}`, indexing: 'AutoRAG' }

const labels = computed(() => {
  const s = new Set()
  for (const it of activity.items) for (const l of it.labels) s.add(l)
  for (const d of docsState.list) if (d.status === 'processing' && STAGE_LABEL[d.stage]) s.add(STAGE_LABEL[d.stage])
  return [...s]
})
</script>

<template>
  <transition name="fade">
    <div v-if="labels.length" class="api-ind">
      <div v-for="l in labels" :key="l" class="api-chip" :class="{ agent: l === 'AutoRAG Agent' }">
        <span class="dot"></span>{{ l }}
      </div>
    </div>
  </transition>
</template>

<style scoped>
.api-ind {
  position: fixed; bottom: 72px; right: max(10px, calc(50% - 185px)); z-index: 30;
  display: flex; flex-direction: column; gap: 4px; align-items: flex-end; pointer-events: none;
}
.api-chip {
  display: flex; align-items: center; gap: 6px;
  background: #fff; color: var(--ink); font-size: 12px; font-weight: 600; font-family: ui-monospace, Consolas, monospace;
  padding: 3px 9px; border-radius: 4px; border: 1px solid #c9cdd3;
}
.api-chip.agent { background: var(--ink); color: #fff; border-color: var(--ink); }
.dot { width: 7px; height: 7px; border-radius: 50%; background: #22a35a; animation: blink 1s infinite; }
@keyframes blink { 50% { opacity: .25; } }
.fade-enter-active, .fade-leave-active { transition: opacity .25s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
