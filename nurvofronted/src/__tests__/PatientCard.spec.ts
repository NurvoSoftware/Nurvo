import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import PatientCard from '@/components/game/PatientCard.vue'
import type { ClinicalContext, PatientProfile } from '@/types/game'

const patient: PatientProfile = {
  name: '陳志明',
  age: 68,
  gender: '男',
  diagnosis: '左膝人工關節置換術後',
  medications: ['Eliquis'],
  medical_history: ['高血壓'],
  allergies: ['Penicillin'],
}

const clinical: ClinicalContext = {
  scenario_title: '術後急性出血與家屬焦慮',
  ward: '7B',
  bed: '12-2',
  hospital_day: '術後第 1 天',
  event: '下床如廁返回後傷口滲血、頭暈冒冷汗',
  event_time: '30 分鐘前',
  vital_signs: {
    temperature_c: 36.8,
    heart_rate: 116,
    respiratory_rate: 22,
    systolic_bp: 92,
    diastolic_bp: 58,
    spo2: 95,
  },
  key_findings: ['Hemovac 30 分鐘引流 180 mL'],
}

describe('PatientCard', () => {
  it('shows ward, bed, the event and every vital sign the ISBAR rubric checks', () => {
    const text = mount(PatientCard, { props: { patient, clinical } }).text()

    expect(text).toContain('7B')
    expect(text).toContain('12-2')
    expect(text).toContain('術後第 1 天')
    expect(text).toContain('30 分鐘前')
    expect(text).toContain('下床如廁返回後傷口滲血、頭暈冒冷汗')
    expect(text).toContain('36.8')
    expect(text).toContain('116')
    expect(text).toContain('22')
    expect(text).toContain('92/58')
    expect(text).toContain('95%')
    expect(text).toContain('Hemovac 30 分鐘引流 180 mL')
  })

  it('still renders a scenario without clinical context (older sessions)', () => {
    const wrapper = mount(PatientCard, { props: { patient } })
    expect(wrapper.text()).toContain('陳志明')
    expect(wrapper.find('.clinical-section').exists()).toBe(false)
  })
})
