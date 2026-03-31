<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useTasks } from '@/composables/useTasks'
import type { Task, TaskUpdate } from '@/types/task.d.ts'
import TaskCreateDialog from '@/components/tasks/TaskCreateDialog.vue'
import TasksTable from '@/components/tasks/TasksTable.vue'
import TaskForm from '@/components/tasks/TaskForm.vue'
import { listAccounts } from '@/api/accounts'
import { listJdAccounts } from '@/api/jd-accounts'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/components/ui/toast'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'

type AccountOption = { name: string; path: string }

const props = defineProps<{
  platform: 'xianyu' | 'jd'
  title: string
  description?: string
  createButtonLabel?: string
}>()

const {
  tasks,
  isLoading,
  error,
  fetchTasks,
  removeTask,
  updateTask,
  startTask,
  stopTask,
  stoppingTaskIds,
} = useTasks()

const visibleTasks = computed(() =>
  tasks.value.filter((task) => (task.platform || 'xianyu') === props.platform)
)
const accountRoute = computed(() => (props.platform === 'jd' ? '/jd-accounts' : '/accounts'))
const accountButtonText = computed(() => (props.platform === 'jd' ? '管理京东账号' : '管理闲鱼账号'))

const isEditDialogOpen = ref(false)
const isCriteriaDialogOpen = ref(false)
const isEditSubmitting = ref(false)
const selectedTask = ref<Task | null>(null)
const criteriaTask = ref<Task | null>(null)
const criteriaDescription = ref('')
const isCriteriaSubmitting = ref(false)
const isDeleteDialogOpen = ref(false)
const taskToDeleteId = ref<number | null>(null)
const accountOptions = ref<AccountOption[]>([])

const taskToDelete = computed(() => {
  if (taskToDeleteId.value === null) return null
  return visibleTasks.value.find((task) => task.id === taskToDeleteId.value) || null
})

function handleDeleteTask(taskId: number) {
  taskToDeleteId.value = taskId
  isDeleteDialogOpen.value = true
}

async function handleConfirmDeleteTask() {
  if (!taskToDelete.value) {
    toast({ title: '未找到要删除的任务', variant: 'destructive' })
    isDeleteDialogOpen.value = false
    return
  }
  try {
    await removeTask(taskToDelete.value.id)
    toast({ title: '任务已删除' })
  } catch (e) {
    toast({ title: '删除任务失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isDeleteDialogOpen.value = false
    taskToDeleteId.value = null
  }
}

function handleEditTask(task: Task) {
  selectedTask.value = task
  isEditDialogOpen.value = true
}

async function handleUpdateTask(data: TaskUpdate) {
  if (!selectedTask.value) return
  isEditSubmitting.value = true
  try {
    await updateTask(selectedTask.value.id, data)
    isEditDialogOpen.value = false
    await fetchTasks()
  } catch (e) {
    toast({ title: '更新任务失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isEditSubmitting.value = false
  }
}

function handleOpenCriteriaDialog(task: Task) {
  criteriaTask.value = task
  criteriaDescription.value = task.description || ''
  isCriteriaDialogOpen.value = true
}

async function handleRefreshCriteria() {
  if (!criteriaTask.value) return
  if (!criteriaDescription.value.trim()) {
    toast({ title: '详细需求不能为空', description: '请填写新的详细需求。', variant: 'destructive' })
    return
  }

  isCriteriaSubmitting.value = true
  try {
    await updateTask(criteriaTask.value.id, { description: criteriaDescription.value })
    isCriteriaDialogOpen.value = false
    await fetchTasks()
  } catch (e) {
    toast({ title: '重新生成失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isCriteriaSubmitting.value = false
  }
}

async function handleStartTask(taskId: number) {
  try {
    await startTask(taskId)
    await fetchTasks()
  } catch (e) {
    toast({ title: '启动任务失败', description: (e as Error).message, variant: 'destructive' })
  }
}

async function handleStopTask(taskId: number) {
  try {
    await stopTask(taskId)
    await fetchTasks()
  } catch (e) {
    toast({ title: '停止任务失败', description: (e as Error).message, variant: 'destructive' })
  }
}

async function handleToggleEnabled(task: Task, enabled: boolean) {
  const previous = task.enabled
  task.enabled = enabled
  try {
    await updateTask(task.id, { enabled })
  } catch (e) {
    task.enabled = previous
    toast({ title: '更新状态失败', description: (e as Error).message, variant: 'destructive' })
  }
}

async function fetchAccountOptions() {
  try {
    accountOptions.value = props.platform === 'jd'
      ? await listJdAccounts()
      : await listAccounts()
  } catch (e) {
    accountOptions.value = []
    toast({ title: '加载账号列表失败', description: (e as Error).message, variant: 'destructive' })
  }
}

onMounted(async () => {
  await fetchAccountOptions()
  await fetchTasks()
})
</script>

<template>
  <div>
    <div class="mb-6 flex items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-gray-800">{{ title }}</h1>
        <p v-if="description" class="mt-1 text-sm text-gray-500">{{ description }}</p>
      </div>
      <div class="flex items-center gap-2">
        <RouterLink :to="accountRoute" class="inline-flex h-10 items-center justify-center rounded-md border border-input bg-background px-4 py-2 text-sm font-medium shadow-sm transition-colors hover:bg-accent hover:text-accent-foreground">
          {{ accountButtonText }}
        </RouterLink>
        <TaskCreateDialog
          :account-options="accountOptions"
          :default-platform="platform"
          :hide-platform-select="true"
          :button-label="createButtonLabel || '+ 创建新任务'"
          :dialog-title="`创建${title}任务`"
          @created="fetchTasks"
        />
      </div>
    </div>

    <Dialog v-model:open="isEditDialogOpen">
      <DialogContent class="sm:max-w-[640px] max-h-[85vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>编辑任务：{{ selectedTask?.task_name }}</DialogTitle>
        </DialogHeader>
        <TaskForm
          v-if="selectedTask"
          mode="edit"
          :initial-data="selectedTask"
          :account-options="accountOptions"
          :default-platform="platform"
          :hide-platform-select="true"
          @submit="(data) => handleUpdateTask(data as TaskUpdate)"
        />
        <DialogFooter>
          <Button type="submit" form="task-form" :disabled="isEditSubmitting">
            {{ isEditSubmitting ? '保存中...' : '保存更改' }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <Dialog v-model:open="isCriteriaDialogOpen">
      <DialogContent class="sm:max-w-[600px]">
        <DialogHeader>
          <DialogTitle>重新生成 AI 标准</DialogTitle>
          <DialogDescription>修改详细需求后，将重新生成分析标准。</DialogDescription>
        </DialogHeader>
        <div class="grid gap-3">
          <label class="text-sm font-medium text-gray-700">详细需求</label>
          <Textarea
            v-model="criteriaDescription"
            class="min-h-[140px]"
            placeholder="请用自然语言详细描述你的购买需求，系统会根据此描述生成分析标准。"
          />
        </div>
        <DialogFooter>
          <Button variant="outline" @click="isCriteriaDialogOpen = false">取消</Button>
          <Button :disabled="isCriteriaSubmitting" @click="handleRefreshCriteria">
            {{ isCriteriaSubmitting ? '生成中...' : '重新生成' }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <div v-if="error" class="relative mb-4 rounded border border-red-400 bg-red-100 px-4 py-3 text-red-700" role="alert">
      <strong class="font-bold">出错了</strong>
      <span class="block sm:inline">{{ error.message }}</span>
    </div>

    <TasksTable
      :tasks="visibleTasks"
      :is-loading="isLoading"
      :stopping-ids="stoppingTaskIds"
      @delete-task="handleDeleteTask"
      @edit-task="handleEditTask"
      @run-task="handleStartTask"
      @stop-task="handleStopTask"
      @refresh-criteria="handleOpenCriteriaDialog"
      @toggle-enabled="handleToggleEnabled"
    />

    <Dialog v-model:open="isDeleteDialogOpen">
      <DialogContent class="sm:max-w-[420px]">
        <DialogHeader>
          <DialogTitle>删除任务</DialogTitle>
          <DialogDescription>
            {{ taskToDelete ? `确定删除任务“${taskToDelete.task_name}”吗？此操作不可恢复。` : '确定删除该任务吗？此操作不可恢复。' }}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" @click="isDeleteDialogOpen = false">取消</Button>
          <Button variant="destructive" @click="handleConfirmDeleteTask">确认删除</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>
