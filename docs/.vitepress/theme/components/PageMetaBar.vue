<script setup lang="ts">
import { useData } from 'vitepress'
import { computed } from 'vue'

defineProps<{
  role?: string
  entry?: string
  since?: string
  prereq?: string
}>()

const { lang } = useData()
const isEn = computed(() => lang.value.startsWith('en'))
</script>

<template>
  <dl v-if="role || entry || since || prereq" class="page-meta" :aria-label="isEn ? 'Page metadata' : '页面信息'">
    <div v-if="role">
      <dt>{{ isEn ? 'Audience' : '适用角色' }}</dt>
      <dd>{{ role }}</dd>
    </div>
    <div v-if="entry">
      <dt>{{ isEn ? 'Entry' : '操作入口' }}</dt>
      <dd>{{ entry }}</dd>
    </div>
    <div v-if="since">
      <dt>{{ isEn ? 'Since' : '起始版本' }}</dt>
      <dd>{{ since }}</dd>
    </div>
    <div v-if="prereq">
      <dt>{{ isEn ? 'Prerequisites' : '前置条件' }}</dt>
      <dd>{{ prereq }}</dd>
    </div>
  </dl>
</template>

<style scoped>
.page-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 8px;
  margin: 12px 0 20px;
  font-size: 0.8125rem;
  line-height: 1.5;
}

.page-meta > div {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  padding: 4px 9px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 6px;
  background: var(--vp-c-bg-soft);
  overflow-wrap: anywhere;
}

.page-meta dt {
  flex-shrink: 0;
  color: var(--vp-c-text-2);
}

.page-meta dd {
  margin: 0;
  color: var(--vp-c-text-1);
  font-weight: 600;
}
</style>
