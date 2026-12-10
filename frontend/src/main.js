import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import { state } from './i18n.js'
import LangView from './views/LangView.vue'
import DocsView from './views/DocsView.vue'
import DocView from './views/DocView.vue'
import AskView from './views/AskView.vue'
import DeadlinesView from './views/DeadlinesView.vue'
import './style.css'

const router = createRouter({
  // 백엔드가 빌드 결과물을 같이 띄울 때 화면 주소(/documents)와 API 주소(/documents)가 겹치지 않도록 # 주소 사용
  history: createWebHashHistory(),
  routes: [
    { path: '/', component: LangView },
    { path: '/documents', component: DocsView },
    { path: '/documents/:id', component: DocView },
    { path: '/ask', component: AskView },
    { path: '/deadlines', component: DeadlinesView },
    { path: '/:p(.*)*', redirect: '/documents' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

// 언어를 아직 안 골랐으면 언어 선택으로. 골랐으면 첫 화면에서 서류함으로 바로.
router.beforeEach((to) => {
  if (!state.lang && to.path !== '/') return '/'
  if (state.lang && to.path === '/' && !to.query.change) return '/documents'
})

if (state.lang) document.documentElement.lang = state.lang
createApp(App).use(router).mount('#app')
