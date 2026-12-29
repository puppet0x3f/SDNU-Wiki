import { createApp, h } from 'vue'
import { RouterView, createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import { ragEnabled } from './rag/client'
import './style.css'
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    '/',
    '/competitions',
    '/labs',
    '/conferences',
    '/opportunity/:id',
    '/courses',
    '/notices',
    '/course/:id/:file?',
    '/notice/:id',
    '/search',
    '/saved',
    '/about',
    ...(ragEnabled ? ['/ask'] : []),
    '/:pathMatch(.*)*',
  ].map((path) => ({ path, name: path.split('/')[1] || 'home', component: App })),
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.path !== from.path) return { top: 0 }
  },
})
createApp({ render: () => h(RouterView) })
  .use(router)
  .mount('#app')
