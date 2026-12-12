<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import NavBar from '@/components/shared/NavBar.vue'
import { listUsers, updateUserRole } from '@/services/apiService'
import { useAuthStore } from '@/stores/authStore'
import type { AdminUser, UserRole } from '@/types/game'

const authStore = useAuthStore()

const users = ref<AdminUser[]>([])
const loading = ref(true)
const loadError = ref('')
const search = ref('')
const savingId = ref<string | null>(null)
const rowError = ref<{ id: string; message: string } | null>(null)

const ROLE_OPTIONS: { label: string; value: UserRole }[] = [
  { label: '一般用戶', value: 'user' },
  { label: '學生', value: 'student' },
  { label: '教師', value: 'teacher' },
  { label: '管理員', value: 'admin' },
]

const ROLE_LABEL: Record<UserRole, string> = {
  user: '一般用戶',
  student: '學生',
  teacher: '教師',
  admin: '管理員',
}

const ROLE_SEVERITY: Record<UserRole, string> = {
  user: 'secondary',
  student: 'info',
  teacher: 'success',
  admin: 'danger',
}

const filtered = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return users.value
  return users.value.filter(
    (u) => u.email.toLowerCase().includes(q) || (u.name ?? '').toLowerCase().includes(q),
  )
})

const roleCounts = computed(() => {
  const counts: Record<string, number> = {}
  for (const u of users.value) counts[u.role] = (counts[u.role] ?? 0) + 1
  return counts
})

onMounted(load)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    users.value = await listUsers()
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : '載入失敗'
  } finally {
    loading.value = false
  }
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('zh-TW')
}

async function onRoleChange(user: AdminUser, role: UserRole) {
  if (role === user.role) return

  const previous = user.role
  savingId.value = user.id
  rowError.value = null
  user.role = role // optimistic — reverted below if the server disagrees

  try {
    const updated = await updateUserRole(user.id, role)
    Object.assign(user, updated)
  } catch (err) {
    user.role = previous
    rowError.value = {
      id: user.id,
      message: err instanceof Error ? err.message : '更新失敗',
    }
  } finally {
    savingId.value = null
  }
}
</script>

<template>
  <div class="admin-page">
    <NavBar />

    <main class="admin-main">
      <header class="admin-header">
        <div>
          <h1>使用者管理</h1>
          <p class="subtitle">指派教師身分。教師可以開班，學生用教師的邀請連結加入。</p>
        </div>
        <div class="role-summary">
          <Tag
            v-for="opt in ROLE_OPTIONS"
            :key="opt.value"
            :value="`${opt.label} ${roleCounts[opt.value] ?? 0}`"
            :severity="ROLE_SEVERITY[opt.value]"
          />
        </div>
      </header>

      <div v-if="loadError" class="banner banner-error">
        {{ loadError }}
        <button class="banner-retry" @click="load">重試</button>
      </div>

      <div class="toolbar">
        <input v-model="search" class="search-input" placeholder="搜尋姓名或 Email" />
        <span class="result-count">{{ filtered.length }} / {{ users.length }} 位</span>
      </div>

      <DataTable
        :value="filtered"
        :loading="loading"
        data-key="id"
        paginator
        :rows="20"
        :rows-per-page-options="[20, 50, 100]"
        striped-rows
        removable-sort
      >
        <template #empty>
          <span class="empty">{{ loading ? '載入中…' : '沒有符合的使用者' }}</span>
        </template>

        <Column field="name" header="姓名" sortable>
          <template #body="{ data }">
            <div class="user-cell">
              <img
                v-if="data.picture_url"
                :src="data.picture_url"
                class="row-avatar"
                alt=""
                referrerpolicy="no-referrer"
              />
              <span v-else class="row-avatar row-avatar-fallback">
                {{ (data.name ?? data.email).slice(0, 1) }}
              </span>
              <span>{{ data.name ?? '—' }}</span>
              <Tag v-if="data.id === authStore.user?.id" value="你" severity="contrast" />
            </div>
          </template>
        </Column>

        <Column field="email" header="Email" sortable />

        <Column field="credits" header="點數" sortable style="width: 90px" />

        <Column field="created_at" header="註冊日" sortable style="width: 120px">
          <template #body="{ data }">{{ formatDate(data.created_at) }}</template>
        </Column>

        <Column field="role" header="身分" sortable style="width: 200px">
          <template #body="{ data }">
            <div class="role-cell">
              <!-- An admin demoting themselves would lock everyone out; the server
                   rejects it too, this just avoids offering the mistake. -->
              <Tag
                v-if="data.id === authStore.user?.id"
                :value="ROLE_LABEL[data.role as UserRole]"
                :severity="ROLE_SEVERITY[data.role as UserRole]"
              />
              <Select
                v-else
                :model-value="data.role"
                :options="ROLE_OPTIONS"
                option-label="label"
                option-value="value"
                :disabled="savingId === data.id"
                class="role-select"
                @update:model-value="(role: UserRole) => onRoleChange(data, role)"
              />
              <span v-if="rowError?.id === data.id" class="row-error">{{ rowError?.message }}</span>
            </div>
          </template>
        </Column>
      </DataTable>
    </main>
  </div>
</template>

<style scoped>
.admin-page {
  min-height: 100vh;
  background: #f8fafc;
}

.admin-main {
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 20px 48px;
}

.admin-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.admin-header h1 {
  font-size: 24px;
  font-weight: 800;
  color: var(--nurvo-text-primary);
  margin: 0 0 4px;
}

.subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0;
}

.role-summary {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.banner {
  border-radius: 10px;
  padding: 12px 16px;
  font-size: 14px;
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
}

.banner-error {
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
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

.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.search-input {
  flex: 0 1 320px;
  font-size: 14px;
  color: #1e293b;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 8px 14px;
  outline: none;
  transition: border-color 0.2s;
}
.search-input:focus {
  border-color: #93c5fd;
}

.result-count {
  font-size: 13px;
  color: #64748b;
}

.user-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.row-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
}

.row-avatar-fallback {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  color: #1d4ed8;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}

.role-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.role-select {
  min-width: 130px;
}

.row-error {
  font-size: 12px;
  color: #b91c1c;
}

.empty {
  font-size: 14px;
  color: #64748b;
}

@media (max-width: 768px) {
  .admin-main {
    padding: 0 12px 32px;
  }
}
</style>
