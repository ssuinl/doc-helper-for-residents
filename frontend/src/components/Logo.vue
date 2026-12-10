<script setup>
// 로고: 서류 한 장 위에 형광펜 한 줄. 이름은 config.js의 BRAND
import { BRAND } from '../config.js'
defineProps({ size: { type: Number, default: 28 }, word: { type: Boolean, default: true }, sub: Boolean })
</script>

<template>
  <span class="logo">
    <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true">
      <rect x="1" y="1" width="30" height="30" rx="8" fill="var(--accent)" />
      <path d="M10 7.5h9l4.5 4.5v12.5a1 1 0 0 1-1 1H10a1 1 0 0 1-1-1v-16a1 1 0 0 1 1-1z" fill="#fff" />
      <path d="M19 7.5V12h4.5" fill="none" stroke="#c9d0ff" stroke-width="1.2" />
      <rect x="7" y="15.2" width="18" height="4.2" rx="1" fill="var(--marker-strong)" transform="rotate(-4 16 17.3)" />
      <path d="M11.5 14.5h8M11.5 17.6h9M11.5 21h6" stroke="var(--ink)" stroke-width="1.4" stroke-linecap="round" />
    </svg>
    <span v-if="word" class="word">
      <span class="name">{{ BRAND.ko }}</span>
      <span v-if="sub" class="latin">{{ BRAND.latin }}</span>
    </span>
    <span v-if="sub" class="tag">{{ BRAND.tagline }}</span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tag { flex-basis: 100%; font-size: 13px; font-weight: 600; color: var(--accent); letter-spacing: 0; margin-top: 2px; }
.word { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.name { font-weight: 800; letter-spacing: -0.02em; font-size: 1.05em; }
.latin { font-size: 0.5em; font-weight: 500; color: var(--sub); letter-spacing: 0; white-space: nowrap; }
</style>
