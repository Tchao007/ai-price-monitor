<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import type { Task, TaskGenerateRequest } from '@/types/task.d.ts'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/components/ui/toast'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import TaskRegionSelector from '@/components/tasks/TaskRegionSelector.vue'

type FormMode = 'create' | 'edit'
type EmittedData = TaskGenerateRequest | Partial<Task>
const AUTO_ACCOUNT_VALUE = '__auto__'

const props = defineProps<{
  mode: FormMode
  initialData?: Task | null
  accountOptions?: { name: string; path: string }[]
  defaultAccount?: string
  defaultPlatform?: 'xianyu' | 'jd'
  hidePlatformSelect?: boolean
}>()

const emit = defineEmits<{
  (e: 'submit', data: EmittedData): void
}>()

const form = ref<any>({})
const keywordRulesInput = ref('')

const effectivePlatform = computed(() => props.defaultPlatform || form.value.platform || 'xianyu')
const showAccountBinding = computed(() => effectivePlatform.value === 'xianyu' || effectivePlatform.value === 'jd')
const accountPlaceholder = computed(() => effectivePlatform.value === 'jd' ? '未绑定（无 Cookie 模式）' : '未绑定（自动选择）')
const accountHelpText = computed(() => effectivePlatform.value === 'jd'
  ? '绑定后会在京东抓取时自动注入 Cookie，可减少登录校验并实现免手动登录。'
  : '绑定后会优先使用指定闲鱼账号；不绑定时系统会自动选择可用账号。')

function parseKeywordText(text: string): string[] {
  const values = String(text || '')
    .split(/[\n,]+/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0)

  const seen = new Set<string>()
  const deduped: string[] = []
  for (const value of values) {
    const key = value.toLowerCase()
    if (seen.has(key)) continue
    seen.add(key)
    deduped.push(value)
  }
  return deduped
}

watchEffect(() => {
  if (props.mode === 'edit' && props.initialData) {
    form.value = {
      ...props.initialData,
      platform: props.initialData.platform || 'xianyu',
      account_state_file: props.initialData.account_state_file || AUTO_ACCOUNT_VALUE,
      analyze_images: props.initialData.analyze_images ?? true,
      free_shipping: props.initialData.free_shipping ?? true,
      new_publish_option: props.initialData.new_publish_option || '__none__',
      region: props.initialData.region || '',
      decision_mode: props.initialData.decision_mode || 'ai',
    }
    keywordRulesInput.value = (props.initialData.keyword_rules || []).join('\n')
  } else {
    form.value = {
      task_name: '',
      platform: props.defaultPlatform || 'xianyu',
      keyword: '',
      description: '',
      analyze_images: true,
      max_pages: 3,
      personal_only: true,
      min_price: undefined,
      max_price: undefined,
      cron: '',
      account_state_file: props.defaultAccount || AUTO_ACCOUNT_VALUE,
      free_shipping: true,
      new_publish_option: '__none__',
      region: '',
      decision_mode: 'ai',
    }
    keywordRulesInput.value = ''
  }
})

function handleSubmit() {
  if (!form.value.task_name || !form.value.keyword) {
    toast({
      title: '信息不完整',
      description: '任务名称和关键词不能为空。',
      variant: 'destructive',
    })
    return
  }

  const decisionMode = form.value.decision_mode || 'ai'
  const platform = props.hidePlatformSelect
    ? (props.defaultPlatform || form.value.platform || 'xianyu')
    : (form.value.platform || 'xianyu')

  if (decisionMode === 'ai' && !String(form.value.description || '').trim()) {
    toast({
      title: '信息不完整',
      description: 'AI 模式下详细需求不能为空。',
      variant: 'destructive',
    })
    return
  }

  const keywordRules = parseKeywordText(keywordRulesInput.value)
  if (decisionMode === 'keyword' && keywordRules.length === 0) {
    toast({
      title: '关键词规则不完整',
      description: '关键词模式下至少需要一个关键词。',
      variant: 'destructive',
    })
    return
  }

  const { id, is_running, ...submitData } = form.value as any

  if (submitData.account_state_file === AUTO_ACCOUNT_VALUE) {
    submitData.account_state_file = null
  }

  if (typeof submitData.region === 'string') {
    submitData.region = submitData.region
      .trim()
      .split('/')
      .map((part: string) => part.trim().replace(/(省|市)$/u, ''))
      .filter((part: string) => part.length > 0)
      .join('/')
  }

  if (submitData.new_publish_option === '__none__') {
    submitData.new_publish_option = ''
  }

  submitData.decision_mode = decisionMode
  submitData.platform = platform
  submitData.analyze_images = submitData.analyze_images !== false
  submitData.keyword_rules = decisionMode === 'keyword' ? keywordRules : []

  if (decisionMode === 'keyword' && !submitData.description) {
    submitData.description = ''
  }

  if (platform === 'jd') {
    submitData.personal_only = false
    submitData.free_shipping = false
    submitData.new_publish_option = ''
    submitData.region = ''
  }

  emit('submit', submitData)
}
</script>

<template>
  <form id="task-form" @submit.prevent="handleSubmit">
    <div class="grid gap-6 py-4">
      <div class="grid grid-cols-4 items-center gap-4">
        <Label for="task-name" class="text-right">任务名称</Label>
        <Input id="task-name" v-model="form.task_name" class="col-span-3" placeholder="例如：索尼 A7M4 相机" required />
      </div>

      <div v-if="!hidePlatformSelect" class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">监控平台</Label>
        <div class="col-span-3">
          <Select v-model="form.platform">
            <SelectTrigger>
              <SelectValue placeholder="请选择平台" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="xianyu">闲鱼</SelectItem>
              <SelectItem value="jd">京东</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label for="keyword" class="text-right">搜索关键词</Label>
        <Input
          id="keyword"
          v-model="form.keyword"
          class="col-span-3"
          :placeholder="effectivePlatform === 'jd' ? '例如：iPhone 16 Pro' : '例如：A7M4'"
          required
        />
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">判断模式</Label>
        <div class="col-span-3">
          <Select v-model="form.decision_mode">
            <SelectTrigger>
              <SelectValue placeholder="请选择判断模式" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ai">AI 判断</SelectItem>
              <SelectItem value="keyword">关键词判断</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label for="description" class="text-right">详细需求</Label>
        <div class="col-span-3 space-y-1">
          <Textarea
            id="description"
            v-model="form.description"
            placeholder="请用自然语言详细描述你的购买需求，系统会根据此描述生成分析标准。"
          />
          <p v-if="form.decision_mode === 'keyword'" class="text-xs text-gray-500">关键词模式下可留空，AI 模式下必填。</p>
        </div>
      </div>

      <div v-if="form.decision_mode === 'ai'" class="grid grid-cols-4 items-center gap-4">
        <Label for="analyze-images" class="text-right">分析商品图片</Label>
        <div class="col-span-3 space-y-1">
          <Switch id="analyze-images" v-model="form.analyze_images" />
          <p class="text-xs text-gray-500">关闭后只分析文字信息，适合纯文本模型或节省 token。</p>
        </div>
      </div>

      <div v-if="form.decision_mode === 'keyword'" class="grid grid-cols-4 gap-4">
        <Label class="pt-2 text-right">关键词规则</Label>
        <div class="col-span-3 space-y-2">
          <p class="text-xs text-gray-500">OR 逻辑：每行一个关键词，或使用英文逗号分隔，命中任一项即推荐。</p>
          <Textarea
            v-model="keywordRulesInput"
            class="min-h-[120px]"
            placeholder="示例：\nA7M4\n验货宝\n全画幅"
          />
        </div>
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">价格范围</Label>
        <div class="col-span-3 flex items-center gap-2">
          <Input type="number" v-model="form.min_price as any" placeholder="最低价" />
          <span>-</span>
          <Input type="number" v-model="form.max_price as any" placeholder="最高价" />
        </div>
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label for="max-pages" class="text-right">搜索页数</Label>
        <Input id="max-pages" v-model.number="form.max_pages" type="number" class="col-span-3" />
      </div>

      <div class="grid grid-cols-4 items-center gap-4">
        <Label for="cron" class="text-right">定时规则</Label>
        <Input id="cron" v-model="form.cron as any" class="col-span-3" placeholder="分 时 日 月 周，例如：0 8 * * *" />
      </div>

      <div v-if="showAccountBinding" class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">绑定账号</Label>
        <div class="col-span-3 space-y-1">
          <Select v-model="form.account_state_file">
            <SelectTrigger>
              <SelectValue :placeholder="accountPlaceholder" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem :value="AUTO_ACCOUNT_VALUE">{{ accountPlaceholder }}</SelectItem>
              <SelectItem v-for="account in accountOptions || []" :key="account.path" :value="account.path">
                {{ account.name }}
              </SelectItem>
            </SelectContent>
          </Select>
          <p class="text-xs text-gray-500">{{ accountHelpText }}</p>
        </div>
      </div>

      <div v-if="effectivePlatform === 'xianyu'" class="grid grid-cols-4 items-center gap-4">
        <Label for="personal-only" class="text-right">仅个人卖家</Label>
        <Switch id="personal-only" v-model="form.personal_only" />
      </div>

      <div v-if="effectivePlatform === 'xianyu'" class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">是否包邮</Label>
        <Switch v-model="form.free_shipping" />
      </div>

      <div v-if="effectivePlatform === 'xianyu'" class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">新发布范围</Label>
        <div class="col-span-3">
          <Select v-model="form.new_publish_option as any">
            <SelectTrigger>
              <SelectValue placeholder="不筛选（默认）" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__none__">不筛选（默认）</SelectItem>
              <SelectItem value="最新">最新</SelectItem>
              <SelectItem value="1天内">1天内</SelectItem>
              <SelectItem value="3天内">3天内</SelectItem>
              <SelectItem value="7天内">7天内</SelectItem>
              <SelectItem value="14天内">14天内</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div v-if="effectivePlatform === 'xianyu'" class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">区域筛选</Label>
        <div class="col-span-3 space-y-1">
          <TaskRegionSelector v-model="form.region as any" />
          <p class="text-xs text-gray-500">区域筛选会显著减少符合条件的商品数量。</p>
        </div>
      </div>

      <div v-else class="grid grid-cols-4 items-center gap-4">
        <Label class="text-right">平台说明</Label>
        <p class="col-span-3 text-xs text-gray-500">京东模块按关键词搜索，可绑定 Cookie 账号，并在发现新商品或价格变化时写入结果并触发通知。</p>
      </div>
    </div>
  </form>
</template>
