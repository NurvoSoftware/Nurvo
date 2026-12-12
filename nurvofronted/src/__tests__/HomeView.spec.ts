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
    // Core goal on top, then the two theory blocks — no tips card, no extra heading.
    const cards = theory.findAll('.theory-card').map((c) => c.find('h3, h4').text())
    expect(cards).toHaveLength(3)
    expect(cards[0]).toContain('本關卡核心目標')
    expect(cards[1]).toContain('ISBAR 結構化交班')
    expect(cards[2]).toContain('Jefferson 同理心量表')
    expect(text).not.toContain('實戰心法')
    expect(text).not.toContain('評分依據')
    expect(text).toContain('各 20 分')
    expect(text).toContain('1–5 分')
    expect(text).not.toContain('加入新手引導')
    expect(theory.find('button.cta-primary').exists()).toBe(true)
  })

  it('no longer advertises the old multi-dimension scoring', () => {
    expect(mount(HomeView).text()).not.toContain('多維度')
  })
})
