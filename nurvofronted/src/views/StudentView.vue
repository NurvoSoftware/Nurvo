<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import NavBar from '@/components/shared/NavBar.vue'
import {
  classLeaderboard,
  joinClass,
  myAssignments,
  myClasses,
  mySessions,
  sessionTranscript,
} from '@/services/apiService'
import { useScenarioStore } from '@/stores/scenarioStore'
import { useGameStore } from '@/stores/gameStore'
import { useAuthStore } from '@/stores/authStore'
import type {
  ChatMessage,
  Leaderboard,
  ScenarioDifficulty,
  SessionSummary,
  StudentAssignment,
  StudentClass,
} from '@/types/game'

const router = useRouter()
const scenarioStore = useScenarioStore()
const gameStore = useGameStore()
const authStore = useAuthStore()

const classes = ref<StudentClass[]>([])
const leaderboards = ref<Record<string, Leaderboard>>({})
const assignments = ref<StudentAssignment[]>([])
const sessions = ref<SessionSummary[]>([])
const loading = ref(true)
const loadError = ref('')

// Join-class modal
const showJoin = ref(false)
const code = ref('')
const joining = ref(false)
const joinError = ref('')

const starting = ref<string | null>(null)
const startError = ref('')

const expandedSession = ref<string | null>(null)
const transcriptBySession = ref<Record<string, ChatMessage[]>>({})
const transcriptLoading = ref<string | null>(null)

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
    ;[classes.value, assignments.value, sessions.value] = await Promise.all([
      myClasses(),
      myAssignments(),
      mySessions(),
    ])
    await loadLeaderboards()
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '載入失敗'
  } finally {
    loading.value = false
  }
}

async function loadLeaderboards() {
  const entries = await Promise.all(
    classes.value.map(async (c) => {
      try {
        return [c.id, await classLeaderboard(c.id)] as const
      } catch {
        return null
      }
    }),
  )
  const map: Record<string, Leaderboard> = {}
  for (const e of entries) if (e) map[e[0]] = e[1]
  leaderboards.value = map
}

function openJoin() {
  code.value = ''
  joinError.value = ''
  showJoin.value = true
}

async function onJoin() {
  const value = code.value.trim()
  if (!value || joining.value) return
  joining.value = true
  joinError.value = ''
  try {
    await joinClass(value)
    showJoin.value = false
    await load()
  } catch (err) {
    joinError.value = err instanceof Error ? err.message : '加入失敗'
  } finally {
    joining.value = false
  }
}

async function startAssignment(a: StudentAssignment) {
  if (starting.value) return
  starting.value = a.id
  startError.value = ''
  try {
    gameStore.reset()
    scenarioStore.reset()
    // Assignment play passes assignment_id, so the backend charges no credits and
    // steers the scenario by the assignment's topic.
    await scenarioStore.fetchScenario(a.difficulty, a.id)
    await authStore.fetchMe()
    await router.push({ name: 'briefing' })
  } catch (err) {
    startError.value = err instanceof Error ? err.message : '無法開始作業，請稍後再試'
    starting.value = null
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
  return iso ? new Date(iso).toLocaleDateString('zh-TW') : '—'
}

function isOverdue(iso: string | null): boolean {
  return !!iso && new Date(iso) < new Date()
}

// Helpers rather than inline template access: the v-if guard on leaderboards[id]
// does not narrow repeated indexing under noUncheckedIndexedAccess.
function rankText(classId: string): string {
  const lb = leaderboards.value[classId]
  return lb ? `第 ${lb.my_rank} / ${lb.total_students} 名` : ''
}

function scoreText(classId: string): string {
  const lb = leaderboards.value[classId]
  if (!lb) return ''
  return lb.my_best_score !== null ? `最高分 ${lb.my_best_score}` : '尚無成績'
}
</script>

<template>
  <div class="student-page">
    <NavBar />

    <main class="student-main">
      <header class="page-header">
        <h1>我的學習</h1>
        <p class="subtitle">加入班級、完成作業並回顧成績。</p>
      </header>

      <div v-if="loadError" class="banner-error">
        {{ loadError }}
        <button class="banner-retry" @click="load">重試</button>
      </div>

      <div class="layout">
        <!-- ===== Left: classes ===== -->
        <aside class="col-left">
          <section class="card">
            <div class="card-head">
              <h2>我的班級</h2>
              <button class="add-btn" title="加入班級" @click="openJoin">＋</button>
            </div>
            <p v-if="loading" class="muted-sm">載入中…</p>
            <p v-else-if="classes.length === 0" class="muted-sm">
              還沒有加入班級。點右上角 ＋ 加入。
            </p>
            <ul v-else class="class-list">
              <li v-for="cls in classes" :key="cls.id" class="class-item">
                <div class="class-info">
                  <span class="class-name">{{ cls.name }}</span>
                  <span class="class-teacher">教師：{{ cls.teacher_name ?? '—' }}</span>
                </div>
                <div v-if="rankText(cls.id)" class="rank">
                  <span class="rank-value">{{ rankText(cls.id) }}</span>
                  <span class="rank-score">{{ scoreText(cls.id) }}</span>
                </div>
              </li>
            </ul>
          </section>
        </aside>

        <!-- ===== Right: status + assignments ===== -->
        <div class="col-right">
          <section class="card">
            <h2>學習狀況</h2>
            <p v-if="loading" class="muted-sm">載入中…</p>
            <p v-else-if="sessions.length === 0" class="muted-sm">還沒有完成的練習。</p>
            <ul v-else class="session-list">
              <li v-for="s in sessions" :key="s.id" class="session">
                <button class="session-head" @click="toggleSession(s.id)">
                  <span class="score-pill">{{ s.overall_score }}</span>
                  <span class="session-label">{{ s.level_label }}</span>
                  <span class="session-date">{{ formatDate(s.completed_at) }}</span>
                  <span class="chevron">{{ expandedSession === s.id ? '▲' : '▼' }}</span>
                </button>

                <div v-if="expandedSession === s.id" class="transcript">
                  <p v-if="transcriptLoading === s.id" class="muted-sm">載入對話中…</p>
                  <p v-else-if="(transcriptBySession[s.id] ?? []).length === 0" class="muted-sm">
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
          </section>

          <section class="card">
            <h2>作業</h2>
            <p v-if="loading" class="muted-sm">載入中…</p>
            <p v-else-if="assignments.length === 0" class="muted-sm">目前沒有被指派的作業。</p>
            <ul v-else class="assignment-list">
              <li v-for="a in assignments" :key="a.id" class="assignment">
                <div class="assignment-info">
                  <div class="assignment-title-row">
                    <span class="assignment-title">{{ a.title }}</span>
                    <span class="diff-badge">{{ DIFFICULTY_LABEL[a.difficulty] }}</span>
                    <span v-if="a.my_attempts > 0" class="done-badge">已完成</span>
                    <span v-else-if="isOverdue(a.due_at)" class="overdue-badge">已逾期</span>
                  </div>
                  <div class="assignment-sub">
                    <span class="assignment-class">{{ a.class_name }}</span>
                    <span v-if="a.due_at" class="muted-sm">截止 {{ formatDate(a.due_at) }}</span>
                    <span v-if="a.my_best_score !== null" class="muted-sm">
                      最高分 {{ a.my_best_score }}
                    </span>
                  </div>
                </div>
                <button class="btn-start" :disabled="starting === a.id" @click="startAssignment(a)">
                  {{ starting === a.id ? '準備中…' : a.my_attempts > 0 ? '再做一次' : '開始' }}
                </button>
              </li>
            </ul>
            <p v-if="startError" class="inline-error">{{ startError }}</p>
            <p class="hint">作業練習不扣點。</p>
          </section>
        </div>
      </div>
    </main>

    <!-- ===== Join-class modal ===== -->
    <div v-if="showJoin" class="modal-overlay" @click.self="showJoin = false">
      <div class="modal">
        <h3>加入班級</h3>
        <p class="modal-hint">輸入教師給你的邀請碼。</p>
        <form @submit.prevent="onJoin">
          <input
            v-model="code"
            class="modal-input"
            placeholder="邀請碼"
            maxlength="16"
            autocapitalize="characters"
            autofocus
          />
          <p v-if="joinError" class="inline-error">{{ joinError }}</p>
          <div class="modal-actions">
            <button type="button" class="btn-ghost" @click="showJoin = false">取消</button>
            <button type="submit" class="btn-primary" :disabled="joining || !code.trim()">
              {{ joining ? '加入中…' : '加入' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.student-page {
  min-height: 100vh;
  background: #f8fafc;
}
.student-main {
  max-width: 1100px;
  margin: 0 auto;
  padding: 0 20px 48px;
}
.page-header h1 {
  font-size: 24px;
  font-weight: 800;
  color: var(--nurvo-text-primary);
  margin: 0 0 4px;
}
.subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0 0 20px;
}

/* two-column layout */
.layout {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 16px;
  align-items: start;
}
@media (max-width: 860px) {
  .layout {
    grid-template-columns: 1fr;
  }
}
.col-right {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 18px;
}
.card h2 {
  font-size: 16px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
  margin: 0 0 12px;
}
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.card-head h2 {
  margin: 0;
}
.add-btn {
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 700;
  line-height: 1;
  color: #2563eb;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.2s;
}
.add-btn:hover {
  background: #dbeafe;
}

/* classes */
.class-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.class-item {
  padding: 12px;
  background: #f8fafc;
  border-radius: 10px;
}
.class-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.class-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
}
.class-teacher {
  font-size: 13px;
  color: #475569;
}
.rank {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #eef2f7;
}
.rank-value {
  font-size: 15px;
  font-weight: 800;
  color: #2563eb;
}
.rank-score {
  font-size: 12px;
  color: #94a3b8;
}

/* sessions */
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
.chevron {
  font-size: 10px;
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

/* assignments */
.assignment-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.assignment {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px;
  background: #f8fafc;
  border-radius: 10px;
}
.assignment-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
  flex-wrap: wrap;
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
.done-badge {
  font-size: 12px;
  font-weight: 700;
  color: #15803d;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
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
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}
.assignment-class {
  font-size: 13px;
  color: #475569;
}
.btn-start {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  background: #2563eb;
  border: none;
  border-radius: 10px;
  padding: 8px 18px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
}
.btn-start:hover:not(:disabled) {
  background: #1d4ed8;
}
.btn-start:disabled {
  background: #93c5fd;
  cursor: not-allowed;
}
.hint {
  font-size: 12px;
  color: #94a3b8;
  margin: 10px 0 0;
}

/* modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 50;
  padding: 20px;
}
.modal {
  background: #fff;
  border-radius: 16px;
  padding: 24px;
  width: 100%;
  max-width: 380px;
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.18);
}
.modal h3 {
  font-size: 18px;
  font-weight: 800;
  color: var(--nurvo-text-primary);
  margin: 0 0 4px;
}
.modal-hint {
  font-size: 13px;
  color: #64748b;
  margin: 0 0 16px;
}
.modal-input {
  width: 100%;
  font-size: 16px;
  letter-spacing: 0.08em;
  color: #1e293b;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 12px 14px;
  outline: none;
  transition: border-color 0.2s;
}
.modal-input:focus {
  border-color: #93c5fd;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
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
.btn-ghost {
  font-size: 14px;
  font-weight: 600;
  color: #475569;
  background: none;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 18px;
  cursor: pointer;
}
.btn-ghost:hover {
  border-color: #94a3b8;
}

.muted-sm {
  font-size: 13px;
  color: #94a3b8;
  margin: 4px 0;
}
.inline-error {
  font-size: 13px;
  color: #b91c1c;
  margin: 10px 0 0;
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
