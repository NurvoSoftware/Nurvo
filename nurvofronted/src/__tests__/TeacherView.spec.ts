import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import TeacherView from '@/views/TeacherView.vue'
import type { TeacherClass } from '@/types/game'

const apiMocks = vi.hoisted(() => ({
  createClass: vi.fn(),
  listClasses: vi.fn(),
  resetInvite: vi.fn(),
}))

vi.mock('@/services/apiService', () => apiMocks)

// NavBar's `/Nurvo_logo.png` import can't be resolved by vitest on Windows.
vi.mock('@/components/shared/NavBar.vue', () => ({ default: { template: '<nav />' } }))

function makeClass(overrides: Partial<TeacherClass> = {}): TeacherClass {
  return {
    id: 'class-1',
    name: '內外科護理 A 班',
    description: null,
    invite_code: 'ABCD2345',
    created_at: '2026-12-01T00:00:00Z',
    member_count: 0,
    ...overrides,
  }
}

async function mountView() {
  const wrapper = mount(TeacherView, {
    global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })
  await flushPromises()
  return wrapper
}

describe('TeacherView create-class dialog', () => {
  beforeEach(() => {
    apiMocks.createClass.mockReset()
    apiMocks.listClasses.mockReset().mockResolvedValue([])
  })

  it('shows only a button until it is clicked, then a dialog with title and description', async () => {
    const wrapper = await mountView()

    expect(wrapper.find('[data-testid="create-dialog"]').exists()).toBe(false)
    expect(wrapper.find('#class-title').exists()).toBe(false)

    await wrapper.get('[data-testid="open-create"]').trigger('click')

    expect(wrapper.find('[data-testid="create-dialog"]').exists()).toBe(true)
    expect(wrapper.find('#class-title').exists()).toBe(true)
    expect(wrapper.find('#class-description').exists()).toBe(true)
  })

  it('cannot be submitted without a title', async () => {
    const wrapper = await mountView()
    await wrapper.get('[data-testid="open-create"]').trigger('click')

    await wrapper.get('#class-description').setValue('只有描述')

    expect(wrapper.get('[data-testid="submit-create"]').attributes('disabled')).toBeDefined()
    await wrapper.get('[data-testid="create-form"]').trigger('submit')
    expect(apiMocks.createClass).not.toHaveBeenCalled()
  })

  it('creates the class with title and description, closes, and lists the new card', async () => {
    apiMocks.createClass.mockResolvedValue(
      makeClass({ name: '產兒科 B 班', description: '週三下午實習組' }),
    )
    const wrapper = await mountView()
    await wrapper.get('[data-testid="open-create"]').trigger('click')

    await wrapper.get('#class-title').setValue('  產兒科 B 班  ')
    await wrapper.get('#class-description').setValue('  週三下午實習組  ')
    await wrapper.get('[data-testid="create-form"]').trigger('submit')
    await flushPromises()

    expect(apiMocks.createClass).toHaveBeenCalledWith('產兒科 B 班', '週三下午實習組')
    expect(wrapper.find('[data-testid="create-dialog"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('產兒科 B 班')
    expect(wrapper.text()).toContain('週三下午實習組')
  })

  it('creates with a title only', async () => {
    apiMocks.createClass.mockResolvedValue(makeClass())
    const wrapper = await mountView()
    await wrapper.get('[data-testid="open-create"]').trigger('click')

    await wrapper.get('#class-title').setValue('內外科護理 A 班')
    await wrapper.get('[data-testid="create-form"]').trigger('submit')
    await flushPromises()

    expect(apiMocks.createClass).toHaveBeenCalledWith('內外科護理 A 班', '')
  })

  it('keeps the dialog open and shows the error when creation fails', async () => {
    apiMocks.createClass.mockRejectedValue(new Error('建立失敗，請稍後再試'))
    const wrapper = await mountView()
    await wrapper.get('[data-testid="open-create"]').trigger('click')

    await wrapper.get('#class-title').setValue('X 班')
    await wrapper.get('[data-testid="create-form"]').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[data-testid="create-dialog"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('建立失敗，請稍後再試')
    expect((wrapper.get('#class-title').element as HTMLInputElement).value).toBe('X 班')
  })

  it('cancel closes the dialog and discards what was typed', async () => {
    const wrapper = await mountView()
    await wrapper.get('[data-testid="open-create"]').trigger('click')
    await wrapper.get('#class-title').setValue('打到一半')

    await wrapper.get('[data-testid="cancel-create"]').trigger('click')
    expect(wrapper.find('[data-testid="create-dialog"]').exists()).toBe(false)

    await wrapper.get('[data-testid="open-create"]').trigger('click')
    expect((wrapper.get('#class-title').element as HTMLInputElement).value).toBe('')
  })

  it('shows the description on an existing class card', async () => {
    apiMocks.listClasses.mockResolvedValue([makeClass({ description: '大三下學期' })])
    const wrapper = await mountView()

    expect(wrapper.get('.class-description').text()).toBe('大三下學期')
  })
})
