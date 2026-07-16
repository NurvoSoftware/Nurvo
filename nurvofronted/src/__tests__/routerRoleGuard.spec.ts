/**
 * Router role guard.
 *
 * This guard is UX, not security — authStore.user.role is client state and anyone
 * can edit it in devtools. require_role on the backend is the real boundary. What
 * these tests pin is that the guard does not disturb the existing B2C client, and
 * that its two failure modes stay distinct: unauthenticated visitors go to login
 * (with their destination remembered), wrong-role users go home (without).
 */
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Components referencing the `/Nurvo_logo.png` public asset cannot be transformed
// under vitest on Windows: fileURLToPath('file:///Nurvo_logo.png') has no drive
// letter and throws. That is the pre-existing failure which leaves
// LevelSelectView.spec.ts running 0 tests. Guards resolve routes without
// rendering them, so stub the two this suite pulls in — NavBar (via HomeView,
// which the router imports statically) and LoginView (the redirect target).
vi.mock('@/components/shared/NavBar.vue', () => ({
  default: { name: 'NavBar', template: '<nav />' },
}))
vi.mock('@/views/LoginView.vue', () => ({
  default: { name: 'LoginView', template: '<div />' },
}))

import router from '@/router'
import { useAuthStore } from '@/stores/authStore'
import type { User, UserRole } from '@/types/game'

function makeUser(role: UserRole): User {
  return {
    id: 'user-1',
    email: 'someone@example.com',
    name: '測試',
    picture_url: null,
    credits: 80,
    role,
  }
}

function signIn(role: UserRole): void {
  const authStore = useAuthStore()
  authStore.token = 'fake-token'
  authStore.user = makeUser(role)
}

function signOut(): void {
  const authStore = useAuthStore()
  authStore.token = null
  authStore.user = null
}

describe('router role guard', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    localStorage.clear()
    await router.replace('/')
    await router.isReady()
  })

  it('lets an admin reach /admin', async () => {
    signIn('admin')
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin')
  })

  it.each<UserRole>(['user', 'student', 'teacher'])(
    'redirects a %s away from /admin to home',
    async (role) => {
      signIn(role)
      await router.push('/admin')
      expect(router.currentRoute.value.name).toBe('home')
    },
  )

  it('does not stash a redirect when the failure is the role, not the login', async () => {
    // nurvo_redirect means "resume this after login", but logging in again will
    // never grant the role — it would send them straight back into the wall.
    signIn('user')
    await router.push('/admin')
    expect(sessionStorage.getItem('nurvo_redirect')).toBeNull()
  })

  it('sends an unauthenticated visitor to login and remembers where they wanted to go', async () => {
    signOut()
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('login')
    expect(sessionStorage.getItem('nurvo_redirect')).toBe('/admin')
  })
})

describe('teacher routes', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    localStorage.clear()
    await router.replace('/')
    await router.isReady()
  })

  it('lets a teacher into /teacher and a class detail page', async () => {
    signIn('teacher')
    await router.push('/teacher')
    expect(router.currentRoute.value.name).toBe('teacher')
    await router.push('/teacher/classes/abc-123')
    expect(router.currentRoute.value.name).toBe('teacher-class')
  })

  it.each<UserRole>(['user', 'student', 'admin'])(
    'redirects a %s away from /teacher to home',
    async (role) => {
      signIn(role)
      await router.push('/teacher')
      expect(router.currentRoute.value.name).toBe('home')
    },
  )

  it('gates the class detail route by role too, not just the list', async () => {
    signIn('student')
    await router.push('/teacher/classes/abc-123')
    expect(router.currentRoute.value.name).toBe('home')
  })
})

describe('student route', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    localStorage.clear()
    await router.replace('/')
    await router.isReady()
  })

  it('lets a student into /student', async () => {
    signIn('student')
    await router.push('/student')
    expect(router.currentRoute.value.name).toBe('student')
  })

  it.each<UserRole>(['user', 'teacher', 'admin'])(
    'redirects a %s away from /student to home',
    async (role) => {
      signIn(role)
      await router.push('/student')
      expect(router.currentRoute.value.name).toBe('home')
    },
  )
})

describe('existing client routes are unaffected', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    sessionStorage.clear()
    localStorage.clear()
    await router.replace('/')
    await router.isReady()
  })

  it.each(['/level-select', '/briefing', '/scene', '/record', '/dashboard'])(
    'still lets a B2C user into %s',
    async (path) => {
      signIn('user')
      await router.push(path)
      expect(router.currentRoute.value.path).toBe(path)
    },
  )

  it.each(['/', '/login'])('keeps %s public', async (path) => {
    signOut()
    await router.push(path)
    expect(router.currentRoute.value.path).toBe(path)
  })

  it('still bounces an unauthenticated user off a protected client route', async () => {
    signOut()
    await router.push('/level-select')
    expect(router.currentRoute.value.name).toBe('login')
  })
})
