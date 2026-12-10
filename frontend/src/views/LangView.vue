<script setup>
import { useRouter, useRoute } from 'vue-router'
import { MAIN_LANGS, OTHER_LANGS, setLang, t, state } from '../i18n.js'

const router = useRouter()
const route = useRoute()
function pick(code) {
  setLang(code)
  router.push('/documents')
}
</script>

<template>
  <div class="lang">
    <button v-if="state.lang && route.query.change" class="back" @click="router.push('/documents')">{{ t('back') }}</button>
    <div class="hero">
      <p class="brand">서류 비서</p>
      <p class="pitch">Korean paperwork, explained in your language.<br /><span class="mark">The original line</span> is always shown.</p>
      <h2>{{ t('chooseLang') }}</h2>
      <p class="muted">Choose your language · 选择语言 · Chọn ngôn ngữ</p>
    </div>

    <div class="main">
      <button v-for="l in MAIN_LANGS" :key="l.code" class="big" :class="{ cur: state.lang === l.code }" @click="pick(l.code)">
        {{ l.name }}
      </button>
    </div>

    <p class="note">{{ t('otherLangsNote') }}</p>
    <div class="others">
      <button v-for="l in OTHER_LANGS" :key="l.code" class="small" :class="{ cur: state.lang === l.code }" @click="pick(l.code)">
        {{ l.name }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.back { background: none; border: none; color: var(--blue); padding: 0; min-height: 44px; font-size: 15px; }
.hero { padding: 36px 0 20px; }
.brand { font-size: 15px; font-weight: 800; letter-spacing: .02em; margin: 0; }
.pitch { font-size: 22px; font-weight: 700; line-height: 1.4; margin: 10px 0 28px; }
.hero h2 { margin: 0 0 2px; font-size: 16px; }
.main { display: grid; gap: 10px; }
.big {
  min-height: 58px; font-size: 19px; font-weight: 700; border-radius: 8px; text-align: left; padding: 0 18px;
  border: 1px solid var(--line); background: var(--paper);
}
.big:hover { border-color: var(--ink); }
.big.cur { border-color: var(--ink); box-shadow: inset 4px 0 0 var(--ink); }
.note { font-size: 13px; color: var(--sub); margin: 24px 0 8px; }
.others { display: flex; flex-wrap: wrap; gap: 8px; }
.small {
  min-height: 44px; padding: 0 14px; border-radius: 8px; border: 1px solid var(--line);
  background: var(--paper); font-size: 15px;
}
.small:hover, .small.cur { border-color: var(--ink); }
</style>
