<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  listJdAccounts,
  getJdAccount,
  createJdAccount,
  updateJdAccount,
  deleteJdAccount,
  type JdAccountItem,
} from '@/api/jd-accounts'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { toast } from '@/components/ui/toast'

const accounts = ref<JdAccountItem[]>([])
const isLoading = ref(false)
const isSaving = ref(false)
const router = useRouter()

const isCreateDialogOpen = ref(false)
const isEditDialogOpen = ref(false)
const isDeleteDialogOpen = ref(false)

const newName = ref('')
const newContent = ref('')
const editName = ref('')
const editContent = ref('')
const deleteName = ref('')

async function fetchAccounts() {
  isLoading.value = true
  try {
    accounts.value = await listJdAccounts()
  } catch (e) {
    toast({ title: '加载京东账号失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isLoading.value = false
  }
}

function openCreateDialog() {
  newName.value = ''
  newContent.value = ''
  isCreateDialogOpen.value = true
}

async function openEditDialog(name: string) {
  isSaving.value = true
  try {
    const detail = await getJdAccount(name)
    editName.value = detail.name
    editContent.value = detail.content
    isEditDialogOpen.value = true
  } catch (e) {
    toast({ title: '加载账号内容失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isSaving.value = false
  }
}

function openDeleteDialog(name: string) {
  deleteName.value = name
  isDeleteDialogOpen.value = true
}

function goCreateTask(name: string) {
  router.push({ path: '/jd', query: { account: name, create: '1' } })
}

async function handleCreateAccount() {
  if (!newName.value.trim() || !newContent.value.trim()) {
    toast({
      title: '信息不完整',
      description: '请填写账号名称并粘贴 Cookie JSON 内容。',
      variant: 'destructive',
    })
    return
  }

  isSaving.value = true
  try {
    await createJdAccount({ name: newName.value.trim(), content: newContent.value.trim() })
    toast({ title: '京东账号已添加' })
    isCreateDialogOpen.value = false
    await fetchAccounts()
  } catch (e) {
    toast({ title: '添加账号失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isSaving.value = false
  }
}

async function handleUpdateAccount() {
  if (!editContent.value.trim()) {
    toast({ title: '内容不能为空', description: '请粘贴新的 Cookie JSON。', variant: 'destructive' })
    return
  }

  isSaving.value = true
  try {
    await updateJdAccount(editName.value, editContent.value.trim())
    toast({ title: '京东账号已更新' })
    isEditDialogOpen.value = false
    await fetchAccounts()
  } catch (e) {
    toast({ title: '更新账号失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isSaving.value = false
  }
}

async function handleDeleteAccount() {
  isSaving.value = true
  try {
    await deleteJdAccount(deleteName.value)
    toast({ title: '京东账号已删除' })
    isDeleteDialogOpen.value = false
    await fetchAccounts()
  } catch (e) {
    toast({ title: '删除账号失败', description: (e as Error).message, variant: 'destructive' })
  } finally {
    isSaving.value = false
  }
}

onMounted(fetchAccounts)
</script>

<template>
  <div>
    <div class="mb-6 flex items-center justify-between">
      <div>
        <h1 class="text-2xl font-bold text-gray-800">京东账号管理</h1>
        <p class="mt-1 text-sm text-gray-500">通过浏览器导出的 Cookie JSON 免手动登录京东，并绑定到监控任务。</p>
      </div>
      <Button @click="openCreateDialog">+ 添加京东账号</Button>
    </div>

    <Card class="mb-6">
      <CardHeader>
        <CardTitle>获取京东 Cookie</CardTitle>
        <CardDescription>支持直接粘贴 Playwright storageState JSON 或浏览器导出的 Cookie 数组 JSON。</CardDescription>
      </CardHeader>
      <CardContent class="text-sm text-gray-600">
        <ol class="list-decimal list-inside space-y-1">
          <li>在浏览器中登录京东网页版，建议使用单独的浏览器资料或无痕窗口。</li>
          <li>使用浏览器 Cookie 导出工具，或 Playwright 的 storage state 导出能力，得到 JSON 内容。</li>
          <li>确认 JSON 中至少包含京东域名相关的 cookies，例如 `jd.com`、`jd.hk`、`passport.jd.com`。</li>
          <li>回到本页点击“添加京东账号”，填写名称并粘贴 JSON 保存。</li>
          <li>在京东任务页面绑定该账号后，抓取器会自动把 Cookie 注入浏览器上下文，实现免手动登录。</li>
        </ol>
      </CardContent>
    </Card>

    <Card>
      <CardHeader>
        <CardTitle>账号列表</CardTitle>
        <CardDescription>京东账号文件默认保存在 `state/jd/` 目录下，可直接绑定到京东监控任务。</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>账号名称</TableHead>
              <TableHead>状态文件</TableHead>
              <TableHead class="text-right">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow v-if="isLoading">
              <TableCell colspan="3" class="h-20 text-center text-muted-foreground">加载中...</TableCell>
            </TableRow>
            <TableRow v-else-if="accounts.length === 0">
              <TableCell colspan="3" class="h-20 text-center text-muted-foreground">暂无京东账号</TableCell>
            </TableRow>
            <TableRow v-else v-for="account in accounts" :key="account.name">
              <TableCell class="font-medium">{{ account.name }}</TableCell>
              <TableCell class="text-sm text-gray-500">{{ account.path }}</TableCell>
              <TableCell class="text-right">
                <div class="flex justify-end gap-2">
                  <Button size="sm" variant="outline" @click="goCreateTask(account.name)">创建任务</Button>
                  <Button size="sm" variant="outline" @click="openEditDialog(account.name)">更新</Button>
                  <Button size="sm" variant="destructive" @click="openDeleteDialog(account.name)">删除</Button>
                </div>
              </TableCell>
            </TableRow>
          </TableBody>
        </Table>
      </CardContent>
    </Card>

    <Dialog v-model:open="isCreateDialogOpen">
      <DialogContent class="sm:max-w-[700px]">
        <DialogHeader>
          <DialogTitle>添加京东账号</DialogTitle>
          <DialogDescription>粘贴导出的 Cookie JSON 或 storageState JSON。</DialogDescription>
        </DialogHeader>
        <div class="space-y-4">
          <div class="grid gap-2">
            <Label>账号名称</Label>
            <Input v-model="newName" placeholder="例如：jd_main" />
          </div>
          <div class="grid gap-2">
            <Label>JSON 内容</Label>
            <Textarea v-model="newContent" class="min-h-[220px]" placeholder="请粘贴京东 Cookie JSON..." />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="isCreateDialogOpen = false">取消</Button>
          <Button :disabled="isSaving" @click="handleCreateAccount">
            {{ isSaving ? '保存中...' : '保存' }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <Dialog v-model:open="isEditDialogOpen">
      <DialogContent class="sm:max-w-[700px]">
        <DialogHeader>
          <DialogTitle>更新账号：{{ editName }}</DialogTitle>
          <DialogDescription>替换当前京东账号的 Cookie JSON。</DialogDescription>
        </DialogHeader>
        <div class="space-y-4">
          <div class="grid gap-2">
            <Label>JSON 内容</Label>
            <Textarea v-model="editContent" class="min-h-[220px]" />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="isEditDialogOpen = false">取消</Button>
          <Button :disabled="isSaving" @click="handleUpdateAccount">
            {{ isSaving ? '保存中...' : '保存' }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <Dialog v-model:open="isDeleteDialogOpen">
      <DialogContent>
        <DialogHeader>
          <DialogTitle>删除账号</DialogTitle>
          <DialogDescription>确认删除京东账号 {{ deleteName }} 吗？该操作不可恢复。</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" @click="isDeleteDialogOpen = false">取消</Button>
          <Button variant="destructive" :disabled="isSaving" @click="handleDeleteAccount">
            {{ isSaving ? '删除中...' : '删除' }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>
