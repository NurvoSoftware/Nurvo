<script setup lang="ts">
import { onMounted, ref } from 'vue'

import NavBar from '@/components/shared/NavBar.vue'
import { createClass, listClasses, resetInvite } from '@/services/apiService'
import type { TeacherClass } from '@/types/game'

const classes = ref<TeacherClass[]>([])
const loading = ref(true)
const loadError = ref('')

// Create-class dialog
const showCreate = ref(false)
const newName = ref('')
const newDescription = ref('')
const creating = ref(false)
const createError = ref('')

const resettingId = ref<string | null>(null)
const copiedId = ref<string | null>(null)

onMounted(load)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    classes.value = await listClasses()
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '載入失敗'
  } finally {
    loading.value = false
  }
}

function openCreate() {
  newName.value = ''
  newDescription.value = ''
  createError.value = ''
  showCreate.value = true
}

function closeCreate() {
  // Not while a request is in flight: the class may still be created after the
  // dialog is gone, and the teacher would not see it appear.
  if (creating.value) return
  showCreate.value = false
}

async function onCreate() {
  const name = newName.value.trim()
  if (!name || creating.value) return
  creating.value = true
  createError.value = ''
  try {
    const created = await createClass(name, newDescription.value.trim())
    classes.value.unshift(created)
    showCreate.value = false
  } catch (err) {
    createError.value = err instanceof Error ? err.message : '建立失敗'
  } finally {
    creating.value = false
  }
}

async function onReset(cls: TeacherClass) {
  if (resettingId.value) return
  resettingId.value = cls.id
  try {
    const updated = await resetInvite(cls.id)
    cls.invite_code = updated.invite_code
  } catch {
    // Leave the old code shown; a failed reset is not destructive.
  } finally {
    resettingId.value = null
  }
}

async function copyCode(cls: TeacherClass) {
  try {
    await navigator.clipboard.writeText(cls.invite_code)
    copiedId.value = cls.id
    setTimeout(() => {
      if (copiedId.value === cls.id) copiedId.value = null
    }, 1500)
  } catch {
    // Clipboard can be blocked; the code is visible to type manually.
  }
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('zh-TW')
}
</script>

<template>
  <div class="teacher-page">
    <NavBar />

    <main class="teacher-main">
      <header class="page-header">
        <div>
          <h1>我的班級</h1>
          <p class="subtitle">建立班級後，把邀請碼給學生加入。你只看得到學生入班後的練習紀錄。</p>
        </div>
        <button class="btn-primary" data-testid="open-create" @click="openCreate">
          ＋ 建立班級
        </button>
      </header>

      <div v-if="loadError" class="banner-error">
        {{ loadError }}
        <button class="banner-retry" @click="load">重試</button>
      </div>

      <p v-if="loading" class="muted">載入中…</p>
      <p v-else-if="classes.length === 0" class="muted">還沒有班級。按「建立班級」建立第一個。</p>

      <ul v-else class="class-list">
        <li v-for="cls in classes" :key="cls.id" class="class-card">
          <div class="class-head">
            <router-link :to="`/teacher/classes/${cls.id}`" class="class-name">
              {{ cls.name }}
            </router-link>
            <span class="member-badge">{{ cls.member_count }} 位學生</span>
          </div>
          <p v-if="cls.description" class="class-description">{{ cls.description }}</p>

          <div class="invite-row">
            <span class="invite-label">邀請碼</span>
            <code class="invite-code">{{ cls.invite_code }}</code>
            <button class="btn-ghost" @click="copyCode(cls)">
              {{ copiedId === cls.id ? '已複製' : '複製' }}
            </button>
            <button class="btn-ghost" :disabled="resettingId === cls.id" @click="onReset(cls)">
              {{ resettingId === cls.id ? '重置中…' : '重置' }}
            </button>
          </div>

          <div class="class-foot">
            <span class="muted-sm">建立於 {{ formatDate(cls.created_at) }}</span>
            <router-link :to="`/teacher/classes/${cls.id}`" class="detail-link">
              查看學生紀錄 →
            </router-link>
          </div>
        </li>
      </ul>
    </main>

    <!-- ===== Create-class dialog ===== -->
    <div v-if="showCreate" class="modal-overlay" @click.self="closeCreate">
      <div
        class="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-dialog-title"
        data-testid="create-dialog"
        @keydown.esc="closeCreate"
      >
        <h3 id="create-dialog-title">建立班級</h3>
        <p class="modal-hint">建立後會產生邀請碼，學生輸入邀請碼即可加入。</p>
        <form data-testid="create-form" @submit.prevent="onCreate">
          <label class="modal-label" for="class-title">標題</label>
          <input
            id="class-title"
            v-model="newName"
            class="modal-input"
            placeholder="例如「內外科護理 A 班」"
            maxlength="100"
            autofocus
          />
          <label class="modal-label" for="class-description">
            描述 <span class="optional">（選填）</span>
          </label>
          <textarea
            id="class-description"
            v-model="newDescription"
            class="modal-input modal-textarea"
            placeholder="例如課程名稱、學期、實習組別"
            maxlength="500"
            rows="3"
          />
          <p v-if="createError" class="inline-error">{{ createError }}</p>
          <div class="modal-actions">
            <button
              type="button"
              class="btn-ghost"
              data-testid="cancel-create"
              :disabled="creating"
              @click="closeCreate"
            >
              取消
            </button>
            <button
              type="submit"
              class="btn-primary"
              data-testid="submit-create"
              :disabled="creating || !newName.trim()"
            >
              {{ creating ? '建立中…' : '建立' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.teacher-page {
  min-height: 100vh;
  background: #f8fafc;
}
.teacher-main {
  max-width: 900px;
  margin: 0 auto;
  padding: 0 20px 48px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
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
.btn-primary {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  background: #2563eb;
  border: none;
  border-radius: 10px;
  padding: 10px 20px;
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
  margin: 20px 0 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.class-card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 16px 18px;
}
.class-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.class-name {
  font-size: 17px;
  font-weight: 700;
  color: var(--nurvo-text-primary);
  text-decoration: none;
}
.class-name:hover {
  color: #2563eb;
}
.class-description {
  font-size: 14px;
  color: #475569;
  margin: 8px 0 0;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.member-badge {
  font-size: 13px;
  font-weight: 700;
  color: #1d4ed8;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 999px;
  padding: 4px 12px;
  white-space: nowrap;
}
.invite-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 12px 0;
  flex-wrap: wrap;
}
.invite-label {
  font-size: 13px;
  color: #64748b;
}
.invite-code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: #0f172a;
  background: #f1f5f9;
  border-radius: 8px;
  padding: 4px 12px;
}
.btn-ghost {
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  background: none;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 5px 12px;
  cursor: pointer;
}
.btn-ghost:hover:not(:disabled) {
  border-color: #94a3b8;
}
.btn-ghost:disabled {
  color: #94a3b8;
  cursor: not-allowed;
}
.class-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.detail-link {
  font-size: 14px;
  font-weight: 600;
  color: #2563eb;
  text-decoration: none;
}
.muted {
  font-size: 14px;
  color: #64748b;
  margin: 20px 0;
}
.muted-sm {
  font-size: 12px;
  color: #94a3b8;
}
.inline-error {
  font-size: 13px;
  color: #b91c1c;
  margin: 10px 0 0;
}
/* Dialog — same look as the join-class dialog in StudentView. */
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
  max-width: 440px;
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
.modal-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  margin: 12px 0 5px;
}
.optional {
  font-weight: 400;
  color: #94a3b8;
}
.modal-input {
  width: 100%;
  box-sizing: border-box;
  font-size: 14px;
  font-family: inherit;
  color: #1e293b;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 14px;
  outline: none;
  transition: border-color 0.2s;
}
.modal-input:focus {
  border-color: #93c5fd;
}
.modal-textarea {
  resize: vertical;
  min-height: 76px;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 18px;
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
  .page-header {
    flex-direction: column;
  }
}
</style>
