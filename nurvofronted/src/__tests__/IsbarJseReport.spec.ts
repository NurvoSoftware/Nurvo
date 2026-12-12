import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import IsbarJseReport from '@/components/dashboard/IsbarJseReport.vue'
import RadarChart from '@/components/dashboard/RadarChart.vue'
import type { IsbarEvaluation, JseEvaluation, ScoreResult } from '@/types/game'

function isbarItem(score: number, feedback = '回饋') {
  return { score, evidence_quotes: [`引述${score}`], missing_elements: [], feedback }
}

const isbar: IsbarEvaluation = {
  I: isbarItem(16),
  S: isbarItem(16),
  B: { score: 13, evidence_quotes: [], missing_elements: ['過敏史'], feedback: '缺過敏史' },
  A: isbarItem(14),
  R: isbarItem(11),
  hallucination_flags: [],
  total_score: 70,
}

const jse: JseEvaluation = {
  perspective_taking: { score: 3, positive_quotes: ['我了解你很擔心'], negative_quotes: [], feedback: 'p' },
  compassionate_care: { score: 4, positive_quotes: [], negative_quotes: ['等一下再說'], feedback: 'c' },
  standing_in_shoes: { score: 2, positive_quotes: [], negative_quotes: [], feedback: 's' },
  total_score: 9,
}

function score(overrides: Partial<ScoreResult> = {}): ScoreResult {
  return {
    session_id: 's1',
    overall_score: 70,
    level_label: '良好',
    dimension_scores: null,
    strengths: [],
    improvements: [],
    key_moments: [],
    isbar_evaluation: isbar,
    jse_evaluation: jse,
    coaching_summary: { strengths: '有量測生命徵象', actionable_improvements: '回應家屬擔憂' },
    ...overrides,
  }
}

describe('IsbarJseReport', () => {
  it('shows the ISBAR total, every section score and the JSE total as separate tracks', () => {
    const wrapper = mount(IsbarJseReport, { props: { score: score() } })
    const text = wrapper.text()

    expect(wrapper.find('.isbar-total').text()).toContain('70')
    const rows = wrapper.findAll('.isbar-row')
    expect(rows.map((r) => r.find('.isbar-letter').text())).toEqual(['I', 'S', 'B', 'A', 'R'])
    expect(rows[2]!.text()).toContain('13')
    expect(rows[2]!.text()).toContain('過敏史')
    expect(wrapper.find('.jse-total').text()).toContain('9')
    expect(wrapper.findAll('.jse-row')).toHaveLength(3)
    expect(text).toContain('我了解你很擔心')
    expect(text).toContain('等一下再說')
    expect(text).toContain('有量測生命徵象')
    expect(text).toContain('回應家屬擔憂')
  })

  it('warns about fabricated content only when there is some', () => {
    expect(mount(IsbarJseReport, { props: { score: score() } }).find('.hallucination').exists()).toBe(false)

    const flagged = score({ isbar_evaluation: { ...isbar, hallucination_flags: ['WBC 15,800'] } })
    const warning = mount(IsbarJseReport, { props: { score: flagged } }).find('.hallucination')
    expect(warning.exists()).toBe(true)
    expect(warning.text()).toContain('WBC 15,800')
  })

  it('reads top to bottom: ISBAR block, then Jefferson block, then the coaching summary', () => {
    const wrapper = mount(IsbarJseReport, { props: { score: score() } })
    const blocks = wrapper.findAll('.report-block').map((b) => b.attributes('data-block'))

    expect(blocks).toEqual(['isbar', 'jse', 'coaching'])
    expect(wrapper.find('[data-block="isbar"] .isbar-total').exists()).toBe(true)
    expect(wrapper.find('[data-block="jse"] .jse-total').exists()).toBe(true)
  })

  it('draws ISBAR as a pentagon on the 0-20 scale inside the ISBAR block', () => {
    const radar = mount(IsbarJseReport, { props: { score: score() } })
      .find('[data-block="isbar"]')
      .findComponent(RadarChart)

    expect(radar.props('axes')).toEqual([
      { label: 'I 身分確認', value: 16, max: 20 },
      { label: 'S 現況', value: 16, max: 20 },
      { label: 'B 背景', value: 13, max: 20 },
      { label: 'A 評估', value: 14, max: 20 },
      { label: 'R 建議', value: 11, max: 20 },
    ])
    expect(radar.findAll('circle')).toHaveLength(5)
  })

  it('draws the empathy chart as a triangle on the 1-5 scale inside the Jefferson block', () => {
    const radar = mount(IsbarJseReport, { props: { score: score() } })
      .find('[data-block="jse"]')
      .findComponent(RadarChart)

    expect(radar.props('axes')).toEqual([
      { label: '觀點取替', value: 3, max: 5 },
      { label: '慈悲關懷', value: 4, max: 5 },
      { label: '設身處地', value: 2, max: 5 },
    ])
    expect(radar.findAll('circle')).toHaveLength(3)
  })
})
