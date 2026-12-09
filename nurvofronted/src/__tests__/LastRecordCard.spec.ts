import { mount, RouterLinkStub } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import LastRecordCard from '@/components/dashboard/LastRecordCard.vue'
import type { LatestRecord } from '@/types/game'

const record: LatestRecord = {
  session_id: 'sess-9',
  difficulty: 'medium',
  completed_at: '2026-10-31T06:03:00Z',
  overall_score: 56,
  level_label: '尚可',
  dimension_scores: {
    empathy: 40,
    guided_questioning: 70,
    family_calming: 30,
    info_gathering: 60,
    response_fluency: 70,
  },
  improvements: ['多安撫家屬'],
  sbar_analysis: null,
}

describe('LastRecordCard', () => {
  it('links the whole card to that session’s full report', () => {
    const wrapper = mount(LastRecordCard, {
      props: { record },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })

    const link = wrapper.findComponent(RouterLinkStub)
    expect(link.props('to')).toEqual({ name: 'history-detail', params: { sessionId: 'sess-9' } })
    expect(link.text()).toContain('家屬安撫')
    expect(link.text()).toContain('查看完整報告')
  })

  it('for an ISBAR-scored session, names the weakest ISBAR section and the coaching advice', () => {
    const item = (score: number) => ({ score, evidence_quotes: [], missing_elements: [], feedback: '' })
    const isbarRecord: LatestRecord = {
      ...record,
      overall_score: 70,
      level_label: '良好',
      dimension_scores: null,
      improvements: [],
      isbar_evaluation: {
        I: item(16),
        S: item(16),
        B: item(13),
        A: item(14),
        R: item(11),
        hallucination_flags: [],
        total_score: 70,
      },
      jse_evaluation: {
        perspective_taking: { score: 3, positive_quotes: [], negative_quotes: [], feedback: '' },
        compassionate_care: { score: 4, positive_quotes: [], negative_quotes: [], feedback: '' },
        standing_in_shoes: { score: 2, positive_quotes: [], negative_quotes: [], feedback: '' },
        total_score: 9,
      },
      coaching_summary: { strengths: '有量測生命徵象並提供保暖', actionable_improvements: '回應家屬對手術延期的擔憂' },
    }

    const wrapper = mount(LastRecordCard, {
      props: { record: isbarRecord },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    const text = wrapper.text()

    expect(text).toContain('ISBAR')
    expect(text).toContain('R 建議')
    expect(text).toContain('11')
    expect(text).toContain('回應家屬對手術延期的擔憂')
    // A complete summary: both tracks' totals, the strengths and the next improvement in full.
    expect(wrapper.find('.last-record-score').text()).toContain('同理心 9/15')
    const summary = wrapper.find('.last-record-summary')
    expect(summary.text()).toContain('有量測生命徵象並提供保暖')
    expect(summary.text()).toContain('回應家屬對手術延期的擔憂')
    // I always gets its own line, even when it is not the weakest section.
    const iLine = wrapper.find('.last-record-identification')
    expect(iLine.text()).toContain('I 身分確認')
    expect(iLine.text()).toContain('16/20')
  })

  it('the I line names what was missing, falling back to the feedback when nothing was', () => {
    const item = (score: number, missing: string[] = [], feedback = '') => ({
      score,
      evidence_quotes: [],
      missing_elements: missing,
      feedback,
    })
    const make = (I: ReturnType<typeof item>): LatestRecord => ({
      ...record,
      dimension_scores: null,
      isbar_evaluation: { I, S: item(18), B: item(18), A: item(18), R: item(18), hallucination_flags: [], total_score: 0 },
    })
    const mountWith = (r: LatestRecord) =>
      mount(LastRecordCard, { props: { record: r }, global: { stubs: { RouterLink: RouterLinkStub } } })

    expect(mountWith(make(item(12, ['交班者單位', '病患年齡']))).find('.last-record-identification').text()).toContain(
      '交班者單位、病患年齡',
    )
    expect(mountWith(make(item(20, [], '身分資訊完整'))).find('.last-record-identification').text()).toContain(
      '身分資訊完整',
    )
  })

  it('legacy records have no I line and keep their improvement list', () => {
    const wrapper = mount(LastRecordCard, { props: { record }, global: { stubs: { RouterLink: RouterLinkStub } } })
    expect(wrapper.find('.last-record-identification').exists()).toBe(false)
    expect(wrapper.find('.last-record-summary').exists()).toBe(false)
    expect(wrapper.text()).toContain('多安撫家屬')
  })
})
