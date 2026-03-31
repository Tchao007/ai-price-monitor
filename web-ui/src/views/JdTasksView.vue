<script setup lang="ts">
import PlatformTasksManager from '@/components/tasks/PlatformTasksManager.vue'
</script>

<template>
  <PlatformTasksManager
    platform="jd"
    title="京东监控"
    description="按关键词管理京东商品价格监控任务，支持绑定 Cookie 账号进行免登录抓取。"
    create-button-label="+ 创建京东任务"
  />
</template>
