import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import LoginView from '@/views/LoginView.vue'

const authMock = vi.hoisted(() => ({
  loginWithGoogle: vi.fn(),
  loginWithEmail: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => authMock,
}))

vi.mock('@/components/shared/BackButton.vue', () => ({ default: { template: '<a />' } }))

// The template's `/Nurvo_logo.png` becomes an import that vitest can't resolve on Windows.
vi.mock('/Nurvo_logo.png', () => ({ default: '' }))

describe('LoginView password visibility', () => {
  beforeEach(() => {
    authMock.loginWithEmail.mockReset()
  })

  it('hides the password by default', () => {
    const wrapper = mount(LoginView)

    expect(wrapper.get('#password').attributes('type')).toBe('password')
    expect(wrapper.get('[data-testid="toggle-password"]').attributes('aria-label')).toBe(
      '顯示密碼',
    )
  })

  it('shows the password after the eye is clicked, and hides it again on a second click', async () => {
    const wrapper = mount(LoginView)
    const toggle = wrapper.get('[data-testid="toggle-password"]')

    await wrapper.get('#password').setValue('Nurvo1234')
    await toggle.trigger('click')

    expect(wrapper.get('#password').attributes('type')).toBe('text')
    expect(toggle.attributes('aria-label')).toBe('隱藏密碼')
    expect((wrapper.get('#password').element as HTMLInputElement).value).toBe('Nurvo1234')

    await toggle.trigger('click')

    expect(wrapper.get('#password').attributes('type')).toBe('password')
  })

  it('does not submit the form when the eye is clicked', async () => {
    const wrapper = mount(LoginView)

    await wrapper.get('#email').setValue('teacher@nurvo.local')
    await wrapper.get('#password').setValue('Nurvo1234')
    await wrapper.get('[data-testid="toggle-password"]').trigger('click')

    expect(wrapper.get('[data-testid="toggle-password"]').attributes('type')).toBe('button')
    expect(authMock.loginWithEmail).not.toHaveBeenCalled()
  })
})
