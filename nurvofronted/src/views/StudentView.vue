<script setup lang="ts">
import { onMounted, ref } from 'vue'

import NavBar from '@/components/shared/NavBar.vue'
import { joinClass, myClasses, mySessions, sessionTranscript } from '@/services/apiService'
import type { ChatMessage, SessionSummary, StudentClass } from '@/types/game'

const classes = ref<StudentClass[]>([])
const sessions = ref<SessionSummary[]>([])
const loading = ref(true)
const loadError = ref('')

const code = ref('')
const joining = ref(false)
const joinError = ref('')
const joinOk = ref('')

const expandedSession = ref<string | null>(null)
const transcriptBySession = ref<Record<string, ChatMessage[]>>({})
const transcriptLoading = ref<string | null>(null)

onMounted(load)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    ;[classes.value, sessions.value] = await Promise.all([myClasses(), mySessions()])
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '載入失敗'
  } finally {
    loading.value = false
  }
}

async function onJoin() {
  const value = code.value.trim()
  if (!value || joining.value) return
  joining.value = true
  joinError.value = ''
  joinOk.value = ''
  try {
    const joined = await joinClass(value)
    joinOk.value = `已加入「${joined.name}」`
    code.value = ''
    classes.value = await myClasses()
  } catch (err) {
    joinError.value = err instanceof Error ? err.message : '加入失敗'
  } finally {
    joining.value = false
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
</script>

<template>
  <div class="student-page">
    <NavBar />

    <main class="student-main">
      <header class="page-header">
        <h1>我的學習</h1>
        <p class="subtitle">用教師給的邀請碼加入班級，並回顧自己的練習成績。</p>
      </header>

      <section class="card join-card">
        <h2>加入班級</h2>
        <form class="join-row" @submit.prevent="onJoin">
          <input
            v-model="code"
            class="join-input"
            placeholder="輸入邀請碼"
            maxlength="16"
            autocapitalize="characters"
          />
          <button class="btn-primary" type="submit" :disabled="joining || !code.trim()">
            {{ joining ? '加入中…' : '加入' }}
          </button>
        </form>
        <p v-if="joinError" class="inline-error">{{ joinError }}</p>
        <p v-if="joinOk" class="inline-ok">{{ joinOk }}</p>
      </section>

      <div v-if="loadError" class="banner-error">
        {{ loadError }}
        <button class="banner-retry" @click="load">重試</button>
      </div>

      <section class="card">
        <h2>我的班級</h2>
        <p v-if="loading" class="muted-sm">載入中…</p>
        <p v-else-if="classes.length === 0" class="muted-sm">還沒有加入任何班級。</p>
        <ul v-else class="class-list">
          <li v-for="cls in classes" :key="cls.id" class="class-item">
            <span class="class-name">{{ cls.name }}</span>
            <span class="class-teacher">教師：{{ cls.teacher_name ?? '—' }}</span>
            <span class="muted-sm">加入於 {{ formatDate(cls.joined_at) }}</span>
          </li>
        </ul>
      </section>

      <section class="card">
        <h2>我的練習成績</h2>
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
    </main>
  </div>
</template>

<style scoped>
.student-page {
  min-height: 100vh;
  background: #f8fafc;
}
.student-main {
  max-width: 760px;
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
.card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 18px;
  margin-bottom: 16px;
}
.card h2 {
  font-size: 16px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
  margin: 0 0 12px;
}
.join-row {
  display: flex;
  gap: 10px;
}
.join-input {
  flex: 1;
  font-size: 15px;
  letter-spacing: 0.08em;
  color: #1e293b;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 14px;
  outline: none;
  transition: border-color 0.2s;
}
.join-input:focus {
  border-color: #93c5fd;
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
  transition: background-color 0.2s;
}
.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}
.btn-primary:disabled {
  background: #93c5fd;
  cursor: not-allowed;
}
.class-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.class-item {
  display: flex;
  align-items: baseline;
  gap: 14px;
  padding: 10px 12px;
  background: #f8fafc;
  border-radius: 10px;
  flex-wrap: wrap;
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
.inline-ok {
  font-size: 13px;
  color: #15803d;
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
@media (max-width: 640px) {
  .join-row {
    flex-direction: column;
  }
}
</style>
