<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import NavBar from '@/components/shared/NavBar.vue'
import {
  assignmentCompletion,
  classRoster,
  createAssignment,
  listAssignments,
  sessionTranscript,
  studentSessions,
} from '@/services/apiService'
import type {
  Assignment,
  AssignmentCompletion,
  ChatMessage,
  ClassRosterEntry,
  ScenarioDifficulty,
  SessionSummary,
} from '@/types/game'

const route = useRoute()
const classId = route.params.id as string

const activeTab = ref<'students' | 'assignments'>('students')

// --- Students tab ---
const roster = ref<ClassRosterEntry[]>([])
const loading = ref(true)
const loadError = ref('')

const expandedStudent = ref<string | null>(null)
const sessionsByStudent = ref<Record<string, SessionSummary[]>>({})
const sessionsLoading = ref<string | null>(null)

const expandedSession = ref<string | null>(null)
const transcriptBySession = ref<Record<string, ChatMessage[]>>({})
const transcriptLoading = ref<string | null>(null)

// --- Assignments tab ---
const assignments = ref<Assignment[]>([])
const assignmentsLoaded = ref(false)
const assignmentsLoading = ref(false)

const newTitle = ref('')
const newTopic = ref('')
const newDifficulty = ref<ScenarioDifficulty>('medium')
const newDue = ref('')
const creating = ref(false)
const createError = ref('')

const expandedAssignment = ref<string | null>(null)
const completionByAssignment = ref<Record<string, AssignmentCompletion[]>>({})
const completionLoading = ref<string | null>(null)

const DIFFICULTY_LABEL: Record<ScenarioDifficulty, string> = {
  easy: '簡單',
  medium: '中等',
  hard: '困難',
}

onMounted(load)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    roster.value = await classRoster(classId)
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '載入失敗'
  } finally {
    loading.value = false
  }
}

async function switchTab(tab: 'students' | 'assignments') {
  activeTab.value = tab
  if (tab === 'assignments' && !assignmentsLoaded.value) await loadAssignments()
}

async function loadAssignments() {
  assignmentsLoading.value = true
  try {
    assignments.value = await listAssignments(classId)
    assignmentsLoaded.value = true
  } catch {
    // Surfaced via the empty state; leave assignmentsLoaded false so a retry can refetch.
  } finally {
    assignmentsLoading.value = false
  }
}

async function onCreateAssignment() {
  if (!newTitle.value.trim() || !newTopic.value.trim() || creating.value) return
  creating.value = true
  createError.value = ''
  try {
    const created = await createAssignment(classId, {
      title: newTitle.value.trim(),
      topic: newTopic.value.trim(),
      difficulty: newDifficulty.value,
      due_at: newDue.value ? new Date(newDue.value).toISOString() : null,
    })
    assignments.value.unshift(created)
    newTitle.value = ''
    newTopic.value = ''
    newDue.value = ''
  } catch (err) {
    createError.value = err instanceof Error ? err.message : '建立失敗'
  } finally {
    creating.value = false
  }
}

async function toggleCompletion(assignmentId: string) {
  if (expandedAssignment.value === assignmentId) {
    expandedAssignment.value = null
    return
  }
  expandedAssignment.value = assignmentId
  if (!completionByAssignment.value[assignmentId]) {
    completionLoading.value = assignmentId
    try {
      completionByAssignment.value[assignmentId] = await assignmentCompletion(
        classId,
        assignmentId,
      )
    } catch {
      completionByAssignment.value[assignmentId] = []
    } finally {
      completionLoading.value = null
    }
  }
}

async function toggleStudent(student: ClassRosterEntry) {
  if (expandedStudent.value === student.id) {
    expandedStudent.value = null
    return
  }
  expandedStudent.value = student.id
  expandedSession.value = null
  if (!sessionsByStudent.value[student.id]) {
    sessionsLoading.value = student.id
    try {
      sessionsByStudent.value[student.id] = await studentSessions(classId, student.id)
    } catch {
      sessionsByStudent.value[student.id] = []
    } finally {
      sessionsLoading.value = null
    }
  }
}

async function toggleSession(sessionId: string) {
  if (expandedSession.value === sessionId) {
    expandedSession.value = null
    return
  }
  expandedSession.value = sessionId
  if (!transcriptBySession.value[sessionId]) {
    transcriptLoading.value = sessionId
    try {
      const t = await sessionTranscript(sessionId)
      transcriptBySession.value[sessionId] = t.chat_messages
    } catch {
      transcriptBySession.value[sessionId] = []
    } finally {
      transcriptLoading.value = null
    }
  }
}

function senderLabel(sender: string): string {
  if (sender === 'nurse') return '護理師'
  if (sender === 'patient') return '病患'
  if (sender.startsWith('family')) return '家屬'
  return sender
}

function formatDate(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString('zh-TW') : '—'
}

function formatDay(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString('zh-TW') : ''
}

function isOverdue(iso: string | null): boolean {
  return !!iso && new Date(iso) < new Date()
}
</script>

<template>
  <div class="detail-page">
    <NavBar />

    <main class="detail-main">
      <router-link to="/teacher" class="back-link">← 我的班級</router-link>

      <div class="tabs">
        <button :class="{ active: activeTab === 'students' }" @click="switchTab('students')">
          學生成績
        </button>
        <button :class="{ active: activeTab === 'assignments' }" @click="switchTab('assignments')">
          作業
        </button>
      </div>

      <!-- ===== Students ===== -->
      <section v-show="activeTab === 'students'">
        <p class="subtitle">只顯示學生加入班級後完成的練習。</p>

        <div v-if="loadError" class="banner-error">
          {{ loadError }}
          <button class="banner-retry" @click="load">重試</button>
        </div>

        <p v-if="loading" class="muted">載入中…</p>
        <p v-else-if="roster.length === 0" class="muted">還沒有學生加入這個班級。</p>

        <ul v-else class="roster">
          <li v-for="student in roster" :key="student.id" class="student">
            <button class="student-head" @click="toggleStudent(student)">
              <span class="student-name">{{ student.name ?? student.email }}</span>
              <span class="student-meta">
                {{ student.completed_count }} 次練習
                <span class="chevron">{{ expandedStudent === student.id ? '▲' : '▼' }}</span>
              </span>
            </button>

            <div v-if="expandedStudent === student.id" class="student-body">
              <p v-if="sessionsLoading === student.id" class="muted-sm">載入中…</p>
              <p
                v-else-if="(sessionsByStudent[student.id] ?? []).length === 0"
                class="muted-sm"
              >
                入班後尚無完成的練習。
              </p>

              <ul v-else class="session-list">
                <li v-for="s in sessionsByStudent[student.id]" :key="s.id" class="session">
                  <button class="session-head" @click="toggleSession(s.id)">
                    <span class="score-pill">{{ s.overall_score }}</span>
                    <span class="session-label">{{ s.level_label }}</span>
                    <span class="session-date">{{ formatDate(s.completed_at) }}</span>
                    <span class="chevron">{{ expandedSession === s.id ? '▲' : '▼' }}</span>
                  </button>

                  <div v-if="expandedSession === s.id" class="transcript">
                    <p v-if="transcriptLoading === s.id" class="muted-sm">載入對話中…</p>
                    <p
                      v-else-if="(transcriptBySession[s.id] ?? []).length === 0"
                      class="muted-sm"
                    >
                      沒有對話紀錄。
                    </p>
                    <div v-else class="messages">
                      <div
                        v-for="(m, i) in transcriptBySession[s.id]"
                        :key="m.id ?? i"
                        class="message"
                        :class="{ 'is-nurse': m.sender === 'nurse' }"
                      >
                        <span class="msg-sender">{{ senderLabel(m.sender) }}</span>
                        <span class="msg-content">{{ m.content }}</span>
                      </div>
                    </div>
                  </div>
                </li>
              </ul>
            </div>
          </li>
        </ul>
      </section>

      <!-- ===== Assignments ===== -->
      <section v-show="activeTab === 'assignments'">
        <form class="create-assignment" @submit.prevent="onCreateAssignment">
          <h2>指派新作業</h2>
          <input v-model="newTitle" class="field" placeholder="作業標題" maxlength="200" />
          <input
            v-model="newTopic"
            class="field"
            placeholder="主題（AI 會依主題生成情境，例如「術後傷口疼痛的溝通」）"
          />
          <div class="create-row">
            <select v-model="newDifficulty" class="field field-select">
              <option value="easy">簡單</option>
              <option value="medium">中等</option>
              <option value="hard">困難</option>
            </select>
            <input v-model="newDue" type="datetime-local" class="field field-date" />
            <button class="btn-primary" type="submit" :disabled="creating">
              {{ creating ? '建立中…' : '指派' }}
            </button>
          </div>
          <p class="hint">截止日可留空。逾期只會標記，學生仍可提交。</p>
          <p v-if="createError" class="inline-error">{{ createError }}</p>
        </form>

        <p v-if="assignmentsLoading" class="muted">載入中…</p>
        <p v-else-if="assignments.length === 0" class="muted">還沒有指派任何作業。</p>

        <ul v-else class="assignment-list">
          <li v-for="a in assignments" :key="a.id" class="assignment">
            <button class="assignment-head" @click="toggleCompletion(a.id)">
              <div class="assignment-title-row">
                <span class="assignment-title">{{ a.title }}</span>
                <span class="diff-badge">{{ DIFFICULTY_LABEL[a.difficulty] }}</span>
                <span v-if="isOverdue(a.due_at)" class="overdue-badge">已逾期</span>
              </div>
              <div class="assignment-sub">
                <span class="assignment-topic">{{ a.topic }}</span>
                <span class="assignment-meta">
                  {{ a.completed_by }} 人完成
                  <span v-if="a.due_at">· 截止 {{ formatDay(a.due_at) }}</span>
                  <span class="chevron">{{ expandedAssignment === a.id ? '▲' : '▼' }}</span>
                </span>
              </div>
            </button>

            <div v-if="expandedAssignment === a.id" class="completion">
              <p v-if="completionLoading === a.id" class="muted-sm">載入中…</p>
              <table v-else class="completion-table">
                <thead>
                  <tr><th>學生</th><th>嘗試次數</th><th>最高分</th></tr>
                </thead>
                <tbody>
                  <tr v-for="c in completionByAssignment[a.id]" :key="c.id">
                    <td>{{ c.name ?? c.email }}</td>
                    <td>{{ c.attempts }}</td>
                    <td>
                      <span v-if="c.best_score !== null" class="best">{{ c.best_score }}</span>
                      <span v-else class="not-done">未完成</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </li>
        </ul>
      </section>
    </main>
  </div>
</template>

<style scoped>
.detail-page {
  min-height: 100vh;
  background: #f8fafc;
}
.detail-main {
  max-width: 820px;
  margin: 0 auto;
  padding: 0 20px 48px;
}
.back-link {
  display: inline-block;
  font-size: 14px;
  color: #2563eb;
  text-decoration: none;
  margin-bottom: 12px;
}
.tabs {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid #e2e8f0;
  margin-bottom: 16px;
}
.tabs button {
  font-size: 15px;
  font-weight: 700;
  color: #64748b;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  padding: 10px 16px;
  cursor: pointer;
  margin-bottom: -1px;
}
.tabs button.active {
  color: #2563eb;
  border-bottom-color: #2563eb;
}
.subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0 0 20px;
}
.roster,
.assignment-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.student,
.assignment {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
}
.student-head {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: none;
  border: none;
  padding: 14px 16px;
  cursor: pointer;
  font-size: 15px;
}
.student-name {
  font-weight: 700;
  color: var(--nurvo-text-primary);
}
.student-meta,
.assignment-meta {
  font-size: 13px;
  color: #64748b;
  display: flex;
  align-items: center;
  gap: 10px;
}
.chevron {
  font-size: 10px;
  color: #94a3b8;
}
.student-body {
  padding: 0 16px 14px;
}
.session-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.session {
  border: 1px solid #eef2f7;
  border-radius: 10px;
  overflow: hidden;
}
.session-head {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 12px;
  background: #f8fafc;
  border: none;
  padding: 10px 14px;
  cursor: pointer;
}
.score-pill {
  font-size: 14px;
  font-weight: 800;
  color: #fff;
  background: #2563eb;
  border-radius: 8px;
  padding: 2px 10px;
}
.session-label {
  font-size: 14px;
  font-weight: 600;
  color: #334155;
}
.session-date {
  margin-left: auto;
  font-size: 12px;
  color: #94a3b8;
}
.transcript {
  padding: 12px 14px;
  background: #fff;
}
.messages {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.message {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 12px;
  border-radius: 10px;
  background: #f1f5f9;
  max-width: 85%;
}
.message.is-nurse {
  align-self: flex-end;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}
.msg-sender {
  font-size: 11px;
  font-weight: 700;
  color: #64748b;
}
.msg-content {
  font-size: 14px;
  color: #1e293b;
  white-space: pre-wrap;
}

/* create assignment */
.create-assignment {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 18px;
  margin-bottom: 16px;
}
.create-assignment h2 {
  font-size: 16px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
  margin: 0 0 12px;
}
.field {
  width: 100%;
  font-size: 14px;
  color: #1e293b;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 14px;
  outline: none;
  margin-bottom: 10px;
  transition: border-color 0.2s;
}
.field:focus {
  border-color: #93c5fd;
}
.create-row {
  display: flex;
  gap: 10px;
  margin-bottom: 4px;
}
.field-select,
.field-date {
  width: auto;
  margin-bottom: 0;
}
.field-select {
  flex: 0 0 auto;
}
.field-date {
  flex: 1;
}
.btn-primary {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  background: #2563eb;
  border: none;
  border-radius: 10px;
  padding: 10px 22px;
  cursor: pointer;
  white-space: nowrap;
}
.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}
.btn-primary:disabled {
  background: #93c5fd;
  cursor: not-allowed;
}
.hint {
  font-size: 12px;
  color: #94a3b8;
  margin: 8px 0 0;
}

/* assignment list */
.assignment-head {
  width: 100%;
  text-align: left;
  background: none;
  border: none;
  padding: 14px 16px;
  cursor: pointer;
}
.assignment-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 4px;
}
.assignment-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
}
.diff-badge {
  font-size: 12px;
  font-weight: 700;
  color: #1d4ed8;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 999px;
  padding: 2px 10px;
}
.overdue-badge {
  font-size: 12px;
  font-weight: 700;
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 999px;
  padding: 2px 10px;
}
.assignment-sub {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.assignment-topic {
  font-size: 13px;
  color: #475569;
}
.completion {
  padding: 0 16px 14px;
}
.completion-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
.completion-table th {
  text-align: left;
  font-size: 12px;
  font-weight: 700;
  color: #94a3b8;
  padding: 6px 8px;
  border-bottom: 1px solid #eef2f7;
}
.completion-table td {
  padding: 8px;
  border-bottom: 1px solid #f1f5f9;
  color: #334155;
}
.best {
  font-weight: 700;
  color: #2563eb;
}
.not-done {
  color: #94a3b8;
}
.muted {
  font-size: 14px;
  color: #64748b;
  margin: 20px 0;
}
.muted-sm {
  font-size: 13px;
  color: #94a3b8;
  margin: 8px 0;
}
.inline-error {
  font-size: 13px;
  color: #b91c1c;
  margin: 8px 0 0;
}
.banner-error {
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 10px;
  padding: 12px 16px;
  font-size: 14px;
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
}
.banner-retry {
  font-size: 13px;
  font-weight: 600;
  color: #b91c1c;
  background: none;
  border: 1px solid #fecaca;
  border-radius: 8px;
  padding: 4px 12px;
  cursor: pointer;
}
</style>
