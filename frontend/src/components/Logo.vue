<script setup>
// 로고: 코발트 사각형 안의 M + 형광펜 한 줄 / 글자 로고 MODAK에 형광펜. 이름은 config.js의 BRAND
import { BRAND } from '../config.js'
defineProps({ size: { type: Number, default: 28 }, word: { type: Boolean, default: true }, sub: Boolean })
</script>

<template>
  <span class="logo">
    <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true" class="mark-icon">
      <rect x="1" y="1" width="30" height="30" rx="8" fill="var(--accent)" />
      <rect x="6.5" y="21" width="19" height="5" rx="1.5" fill="var(--marker-strong)" transform="rotate(-5 16 23.5)" />
      <path d="M9.5 22V9.5l6.5 7 6.5-7V22" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
    <span v-if="word" class="word">
      <span class="name" :aria-label="BRAND.ko"><span class="hl">{{ BRAND.ko }}</span></span>
      <span v-if="sub" class="latin">{{ BRAND.latin }}</span>
    </span>
    <span v-if="sub" class="tag">{{ BRAND.tagline }}</span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.mark-icon { flex: none; }
.word { display: flex; flex-direction: column; line-height: 1.1; min-width: 0; }
.name { font-family: 'Instrument Sans', sans-serif; font-weight: 700; letter-spacing: 0.02em; font-size: 1.25em; }
.hl {
  position: relative; z-index: 0; padding: 0 3px;
  background: linear-gradient(transparent 52%, var(--marker-strong) 52%, var(--marker-strong) 92%, transparent 92%);
}
.latin { font-size: 0.5em; font-weight: 500; color: var(--sub); letter-spacing: 0; white-space: nowrap; margin-top: 3px; }
.tag { flex-basis: 100%; font-size: 13px; font-weight: 600; color: var(--accent); letter-spacing: 0; margin-top: 4px; }
</style>
