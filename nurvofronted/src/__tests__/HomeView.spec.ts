import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import HomeView from '@/views/HomeView.vue'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/components/shared/NavBar.vue', () => ({ default: { template: '<nav />' } }))

describe('HomeView', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('states the theoretical basis: the researcher’s guide text and both scoring frameworks', () => {
    const wrapper = mount(HomeView)
    const theory = wrapper.find('.theory-section')

    expect(theory.exists()).toBe(true)
    const text = theory.text()
    expect(text).toContain('歡迎來到「生成式 AI 輔助護病溝通模擬教學系統」！')
    expect(text).toContain('本關卡核心目標')
    expect(text).toContain('臨床溝通與 ISBAR 實戰心法')
    expect(text).toContain('先處理情緒，再處理事情')
    expect(theory.findAll('.isbar-tip')).toHaveLength(5)
    expect(text).toContain('Jefferson')
    expect(text).toContain('各 20 分')
    expect(text).toContain('1–5 分')
    expect(text).not.toContain('加入新手引導')
    expect(theory.find('button.cta-primary').exists()).toBe(true)
  })

  it('no longer advertises the old multi-dimension scoring', () => {
    expect(mount(HomeView).text()).not.toContain('多維度')
  })
})
