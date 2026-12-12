import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import TeacherClassView from '@/views/TeacherClassView.vue'
import type { ClassRosterEntry, SessionSummary } from '@/types/game'

const apiMocks = vi.hoisted(() => ({
  assignmentCompletion: vi.fn(),
  classRoster: vi.fn(),
  createAssignment: vi.fn(),
  exportClass: vi.fn(),
  listAssignments: vi.fn(),
  sessionTranscript: vi.fn(),
  studentSessions: vi.fn(),
}))

vi.mock('@/services/apiService', () => apiMocks)
vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'class-1' } }) }))

// NavBar's `/Nurvo_logo.png` import can't be resolved by vitest on Windows.
vi.mock('@/components/shared/NavBar.vue', () => ({ default: { template: '<nav />' } }))

const roster: ClassRosterEntry[] = [
  {
    id: 'stu-1',
    name: '王小美',
    email: 'mei@example.com',
    joined_at: '2026-12-01T00:00:00Z',
    completed_count: 2,
  },
]

const sessions: SessionSummary[] = [
  {
    id: 'ses-1',
    difficulty: 'hard',
    completed_at: '2026-12-10T08:00:00Z',
    overall_score: 70,
    level_label: '良好',
  },
  {
    id: 'ses-2',
    difficulty: 'easy',
    completed_at: '2026-12-11T08:00:00Z',
    overall_score: 88,
    level_label: '優秀',
  },
]

let downloads: string[]

async function mountView() {
  const wrapper = mount(TeacherClassView, {
    global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })
  await flushPromises()
  return wrapper
}

async function expandStudent(wrapper: Awaited<ReturnType<typeof mountView>>) {
  await wrapper.get('.student-head').trigger('click')
  await flushPromises()
}

describe('TeacherClassView export', () => {
  beforeEach(() => {
    Object.values(apiMocks).forEach((m) => m.mockReset())
    apiMocks.classRoster.mockResolvedValue(roster)
    apiMocks.studentSessions.mockResolvedValue(sessions)
    apiMocks.exportClass.mockResolvedValue(new Blob(['file']))

    // jsdom has no object URLs and would try to navigate on anchor clicks.
    downloads = []
    URL.createObjectURL = vi.fn(() => 'blob:mock')
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      downloads.push(this.download)
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('offers the three exports in a dropdown', async () => {
    const wrapper = await mountView()

    const options = wrapper.get('[data-testid="export-kind"]').findAll('option')
    expect(options.map((o) => o.attributes('value'))).toEqual([
      'gradebook',
      'transcripts',
      'handbook',
    ])
    expect(options[2]!.text()).toContain('專家手冊')
  })

  it('downloads the whole-class gradebook with nothing selected', async () => {
    const wrapper = await mountView()

    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()

    expect(apiMocks.exportClass).toHaveBeenCalledWith('class-1', 'gradebook', [], false)
    expect(downloads).toHaveLength(1)
    expect(downloads[0]).toMatch(/^成績總表_\d{4}-\d{2}-\d{2}\.xlsx$/)
  })

  it('will not download a Word export until a session is ticked', async () => {
    const wrapper = await mountView()
    await wrapper.get('[data-testid="export-kind"]').setValue('handbook')

    const button = wrapper.get('[data-testid="export-download"]')
    expect(button.attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="export-hint"]').text()).toContain('請先')

    await button.trigger('click')
    expect(apiMocks.exportClass).not.toHaveBeenCalled()
  })

  it('exports the ticked sessions as a handbook, with the blind option', async () => {
    const wrapper = await mountView()
    await expandStudent(wrapper)

    await wrapper.get('[data-testid="select-session-ses-2"]').setValue(true)
    await wrapper.get('[data-testid="export-kind"]').setValue('handbook')
    await wrapper.get('[data-testid="hide-ai"]').setValue(true)
    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()

    expect(apiMocks.exportClass).toHaveBeenCalledWith('class-1', 'handbook', ['ses-2'], true)
    expect(downloads[0]).toMatch(/^專家手冊_盲測版_\d{4}-\d{2}-\d{2}\.docx$/)
  })

  it('only shows the blind option for the handbook, and never sends it otherwise', async () => {
    const wrapper = await mountView()
    await expandStudent(wrapper)
    await wrapper.get('[data-testid="select-session-ses-1"]').setValue(true)

    await wrapper.get('[data-testid="export-kind"]').setValue('handbook')
    await wrapper.get('[data-testid="hide-ai"]').setValue(true)
    await wrapper.get('[data-testid="export-kind"]').setValue('transcripts')
    expect(wrapper.find('[data-testid="hide-ai"]').exists()).toBe(false)

    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()

    expect(apiMocks.exportClass).toHaveBeenCalledWith('class-1', 'transcripts', ['ses-1'], false)
    expect(downloads[0]).toMatch(/^對話逐字稿與護理紀錄_\d{4}-\d{2}-\d{2}\.docx$/)
  })

  it('selects and clears all of a student’s sessions at once', async () => {
    const wrapper = await mountView()
    await expandStudent(wrapper)

    await wrapper.get('[data-testid="select-all-stu-1"]').trigger('click')
    expect(wrapper.get('[data-testid="export-hint"]').text()).toContain('已勾選 2 場')

    await wrapper.get('[data-testid="export-kind"]').setValue('transcripts')
    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()
    expect(apiMocks.exportClass).toHaveBeenCalledWith(
      'class-1',
      'transcripts',
      ['ses-1', 'ses-2'],
      false,
    )

    await wrapper.get('[data-testid="select-all-stu-1"]').trigger('click')
    expect(wrapper.get('[data-testid="export-download"]').attributes('disabled')).toBeDefined()
  })

  it('ticking a session does not open its transcript', async () => {
    const wrapper = await mountView()
    await expandStudent(wrapper)

    await wrapper.get('[data-testid="select-session-ses-1"]').setValue(true)

    expect(apiMocks.sessionTranscript).not.toHaveBeenCalled()
  })

  it('shows the server’s reason when the export is refused', async () => {
    apiMocks.exportClass.mockRejectedValue(new Error('所選場次包含舊版評分'))
    const wrapper = await mountView()

    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()

    expect(wrapper.get('[data-testid="export-error"]').text()).toContain('所選場次包含舊版評分')
    expect(downloads).toHaveLength(0)
  })

  it('drops a stale refusal once the selection or the kind changes', async () => {
    apiMocks.exportClass.mockRejectedValue(new Error('以下場次是舊版評分'))
    const wrapper = await mountView()
    await expandStudent(wrapper)

    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-testid="export-error"]').attributes('role')).toBe('alert')

    await wrapper.get('[data-testid="select-session-ses-1"]').setValue(true)
    expect(wrapper.find('[data-testid="export-error"]').exists()).toBe(false)

    await wrapper.get('[data-testid="export-download"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="export-error"]').exists()).toBe(true)

    await wrapper.get('[data-testid="export-kind"]').setValue('transcripts')
    expect(wrapper.find('[data-testid="export-error"]').exists()).toBe(false)
  })

  it('clears every tick at once', async () => {
    const wrapper = await mountView()
    await expandStudent(wrapper)
    await wrapper.get('[data-testid="select-all-stu-1"]').trigger('click')

    await wrapper.get('[data-testid="clear-selection"]').trigger('click')

    expect(wrapper.get('[data-testid="export-hint"]').text()).toContain('全班')
    expect(wrapper.find('[data-testid="clear-selection"]').exists()).toBe(false)
  })
})
