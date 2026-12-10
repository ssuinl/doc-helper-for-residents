<script setup>
import { useRouter, useRoute } from 'vue-router'
import { MAIN_LANGS, OTHER_LANGS, setLang, t, state } from '../i18n.js'
import Logo from '../components/Logo.vue'
import Icon from '../components/Icon.vue'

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

    <header class="hero">
      <Logo :size="44" sub class="brandmark" />
      <h1>Korean paperwork, read <span class="mark">line by line</span> in your language.</h1>
      <p class="lead">Bills, school letters, hospital notices. Ask in your language and see the exact Korean line the answer comes from.</p>
    </header>

    <p class="label">{{ t('chooseLang') }} · Choose your language</p>
    <div class="group main">
      <button v-for="l in MAIN_LANGS" :key="l.code" class="row" :class="{ cur: state.lang === l.code }" @click="pick(l.code)">
        <span>{{ l.name }}</span>
        <Icon name="chevron" :size="18" class="chev" />
      </button>
    </div>

    <p class="note">{{ t('otherLangsNote') }}</p>
    <div class="others">
      <button v-for="l in OTHER_LANGS" :key="l.code" class="chip" :class="{ cur: state.lang === l.code }" @click="pick(l.code)">
        {{ l.name }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.back { background: none; border: none; color: var(--accent); padding: 0; min-height: 44px; font-size: 15px; font-weight: 500; }
.hero { padding: 40px 4px 28px; animation: rise .6s var(--ease) both; }
.brandmark { font-size: 24px; }
.hero h1 { font-size: 30px; line-height: 1.18; letter-spacing: -0.035em; font-weight: 600; margin: 28px 0 12px; }
.lead { font-size: 16px; color: var(--sub); margin: 0; line-height: 1.5; }
.label { font-size: 13px; font-weight: 600; color: var(--sub); margin: 8px 4px 8px; }
.row {
  width: 100%; min-height: 58px; padding: 0 16px; background: none; border: none; border-top: 1px solid var(--line);
  display: flex; align-items: center; justify-content: space-between; font-size: 18px; font-weight: 600; text-align: left;
  transition: background .15s;
}
.row:first-child { border-top: none; }
.row:hover { background: #f6f7f9; }
.row:active { background: var(--accent-soft); }
.row.cur { color: var(--accent); }
.chev { color: var(--faint); transition: transform .15s var(--ease); }
.row:hover .chev { transform: translateX(2px); }
.note { font-size: 13px; color: var(--sub); margin: 22px 4px 10px; }
.others { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  min-height: 44px; padding: 0 16px; border-radius: 999px; border: none; background: var(--surface);
  font-size: 15px; transition: transform .12s var(--ease), box-shadow .15s;
}
.chip:hover { box-shadow: 0 0 0 1px var(--surface-2); }
.chip:active { transform: scale(.97); }
.chip.cur { box-shadow: 0 0 0 1.5px var(--accent); color: var(--accent); }
@keyframes rise { from { opacity: 0; transform: translateY(12px); } }
</style>
