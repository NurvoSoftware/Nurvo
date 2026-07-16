<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import NavBar from '@/components/shared/NavBar.vue'
import { classRoster, sessionTranscript, studentSessions } from '@/services/apiService'
import type { ChatMessage, ClassRosterEntry, SessionSummary } from '@/types/game'

const route = useRoute()
const classId = route.params.id as string

const roster = ref<ClassRosterEntry[]>([])
const loading = ref(true)
const loadError = ref('')

const expandedStudent = ref<string | null>(null)
const sessionsByStudent = ref<Record<string, SessionSummary[]>>({})
const sessionsLoading = ref<string | null>(null)

const expandedSession = ref<string | null>(null)
const transcriptBySession = ref<Record<string, ChatMessage[]>>({})
const transcriptLoading = ref<string | null>(null)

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
</script>

<template>
  <div class="detail-page">
    <NavBar />

    <main class="detail-main">
      <router-link to="/teacher" class="back-link">← 我的班級</router-link>
      <h1>學生練習紀錄</h1>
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
.detail-main h1 {
  font-size: 22px;
  font-weight: 800;
  color: var(--nurvo-text-primary);
  margin: 0 0 4px;
}
.subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0 0 20px;
}
.roster {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.student {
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
.student-meta {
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
