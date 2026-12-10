<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { t, state, langName } from './i18n.js'
import { USE_MOCK } from './api.js'
import ApiIndicator from './components/ApiIndicator.vue'
import Icon from './components/Icon.vue'
import Logo from './components/Logo.vue'

const route = useRoute()
const isLang = computed(() => route.path === '/')
const title = computed(() => {
  if (route.path.startsWith('/documents/')) return t('originalKo')
  if (route.path.startsWith('/documents')) return t('tabDocs')
  if (route.path.startsWith('/ask')) return t('tabAsk')
  if (route.path.startsWith('/deadlines')) return t('tabDeadlines')
  return t('app')
})
</script>

<template>
  <div class="phone">
    <header v-if="!isLang" class="topbar">
      <router-link to="/documents" class="home" :aria-label="t('tabDocs')">
        <Logo :size="30" :word="false" />
        <span class="page">{{ title }}</span>
      </router-link>
      <router-link class="lang-pill" :to="{ path: '/', query: { change: 1 } }"><Icon name="globe" :size="16" />{{ langName(state.lang) }}</router-link>
    </header>

    <main class="content" :class="{ 'no-tabs': isLang }">
      <router-view v-slot="{ Component, route: r }">
        <transition name="page" mode="out-in"><component :is="Component" :key="r.path" /></transition>
      </router-view>
    </main>

    <nav v-if="!isLang" class="tabs">
      <router-link to="/documents" :class="{ on: route.path.startsWith('/documents') }">
        <Icon name="doc" />{{ t('tabDocs') }}
      </router-link>
      <router-link to="/ask" :class="{ on: route.path.startsWith('/ask') }">
        <Icon name="ask" />{{ t('tabAsk') }}
      </router-link>
      <router-link to="/deadlines" :class="{ on: route.path.startsWith('/deadlines') }">
        <Icon name="calendar" />{{ t('tabDeadlines') }}
      </router-link>
    </nav>

    <ApiIndicator />
    <div v-if="USE_MOCK" class="mock-tag">MOCK</div>
  </div>
</template>
