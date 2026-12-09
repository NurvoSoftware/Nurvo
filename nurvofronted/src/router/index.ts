import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import type { UserRole } from '@/types/game'
import HomeView from '../views/HomeView.vue'

const ROLE_GUARDS: Record<string, UserRole[]> = {
  admin: ['admin'],
  teacher: ['teacher'],
  'teacher-class': ['teacher'],
  student: ['student'],
}

// Derived, not hand-listed: a role-gated route is always auth-gated too. Keeping
// two parallel sets in sync by memory is how you end up running a role check on a
// visitor whose authStore.user is still null.
const PROTECTED = new Set([
  'level-select',
  'briefing',
  'scene',
  'record',
  'dashboard',
  'cookbook',
  'history',
  'history-detail',
  ...Object.keys(ROLE_GUARDS),
])

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
    },
    {
      path: '/auth/callback',
      name: 'auth-callback',
      component: () => import('../views/AuthCallbackView.vue'),
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
    },
    {
      path: '/briefing',
      name: 'briefing',
      component: () => import('../views/BriefingView.vue'),
    },
    {
      path: '/level-select',
      name: 'level-select',
      component: () => import('../views/LevelSelectView.vue'),
    },
    {
      path: '/scene',
      name: 'scene',
      component: () => import('../views/SceneView.vue'),
    },
    {
      path: '/record',
      name: 'record',
      component: () => import('../views/RecordView.vue'),
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('../views/DashboardView.vue'),
    },
    {
      path: '/cookbook',
      name: 'cookbook',
      component: () => import('../views/CookbookView.vue'),
    },
    {
      path: '/history',
      name: 'history',
      component: () => import('../views/HistoryView.vue'),
    },
    {
      path: '/history/:sessionId',
      name: 'history-detail',
      component: () => import('../views/HistoryDetailView.vue'),
    },
    {
      path: '/admin',
      name: 'admin',
      component: () => import('../views/AdminView.vue'),
    },
    {
      path: '/teacher',
      name: 'teacher',
      component: () => import('../views/TeacherView.vue'),
    },
    {
      path: '/teacher/classes/:id',
      name: 'teacher-class',
      component: () => import('../views/TeacherClassView.vue'),
    },
    {
      path: '/student',
      name: 'student',
      component: () => import('../views/StudentView.vue'),
    },
  ],
})

// This guard is UX, not security: authStore.user.role is client state and anyone
// can edit it in devtools. require_role on the backend is the real boundary.
router.beforeEach((to) => {
  const name = to.name as string
  if (!PROTECTED.has(name)) return

  const authStore = useAuthStore()
  if (!authStore.isAuthenticated) {
    sessionStorage.setItem('nurvo_redirect', to.fullPath)
    return { name: 'login' }
  }

  const allowed = ROLE_GUARDS[name]
  if (allowed && !allowed.includes(authStore.user!.role)) {
    // Home, not login: they are authenticated, so bouncing them to a login page
    // they would immediately pass is a redirect loop and a lie about the problem.
    // Deliberately no nurvo_redirect — logging in again will not grant the role.
    return { name: 'home' }
  }
})

export default router
