import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import RecordView from '@/views/RecordView.vue'

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useRoute: () => ({ query: {} }),
  onBeforeRouteLeave: vi.fn(),
}))
vi.mock('@/services/apiService', () => ({ submitRecord: vi.fn() }))
vi.mock('@/components/shared/NavBar.vue', () => ({ default: { template: '<nav />' } }))

describe('RecordView', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('reminds the student to use ISBAR above the textbox, without spelling out each section', async () => {
    const wrapper = mount(RecordView, { global: { stubs: { BackButton: true } } })

    const hint = wrapper.find('.record-guide')
    expect(hint.text()).toContain('ISBAR')
    expect(hint.findAll('li')).toHaveLength(0)
    expect(hint.text()).not.toContain('床號')

    const textarea = wrapper.find('textarea')
    expect(textarea.attributes('placeholder')).not.toMatch(/ISBAR|床號/)
    await textarea.setValue('7B 12-2 床王小明')
    expect(wrapper.find('.record-guide').exists()).toBe(true)
  })
})
