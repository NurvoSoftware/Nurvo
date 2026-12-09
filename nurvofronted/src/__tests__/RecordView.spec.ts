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

  it('shows the ISBAR guide above the textbox, not inside it, so it stays visible while typing', async () => {
    const wrapper = mount(RecordView, { global: { stubs: { BackButton: true } } })

    const guide = wrapper.findAll('.record-guide li')
    expect(guide.map((li) => li.find('.record-guide__letter').text())).toEqual(['I', 'S', 'B', 'A', 'R'])
    expect(guide[0]!.text()).toContain('床號')

    const textarea = wrapper.find('textarea')
    expect(textarea.attributes('placeholder')).not.toMatch(/ISBAR|床號/)
    await textarea.setValue('7B 12-2 床王小明')
    expect(wrapper.findAll('.record-guide li')).toHaveLength(5)
  })
})
