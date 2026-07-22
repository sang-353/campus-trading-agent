<template>
  <div class="bubble-wrapper" :class="{ user: message.role === 'user' }">
    <div class="bubble" :class="bubbleClass">
      <!-- 普通文本 / Markdown -->
      <div v-if="message.type === 'text'" class="markdown-body" v-html="rendered"></div>

      <!-- 确认卡片 -->
      <ConfirmCard
        v-else-if="message.type === 'confirm'"
        :interrupt-data="message.interruptData || {}"
        @confirm="(fields) => $emit('confirm', fields)"
        @cancel="$emit('confirm-cancel')"
      />

      <!-- 商品卡片 -->
      <div v-else-if="message.type === 'goods'" class="goods-card">
        <div class="goods-name">{{ message.content }}</div>
        <div v-if="message.goodsData" class="goods-meta">
          <span v-if="message.goodsData.price" class="goods-price">¥{{ message.goodsData.price }}</span>
          <span v-if="message.goodsData.condition" class="goods-condition">{{ message.goodsData.condition }}</span>
        </div>
      </div>

      <!-- 思考中（流式渲染中的空白内容） -->
      <div v-else-if="message.type === 'thinking'" class="thinking-dots">
        <span class="dot"></span>
        <span class="dot"></span>
        <span class="dot"></span>
      </div>
    </div>
    <div v-if="message.error" class="bubble-error">
      <span>{{ message.error }}</span>
      <button class="retry-btn" @click="$emit('retry')">重试</button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import ConfirmCard from './ConfirmCard.vue'

const props = defineProps({
  message: { type: Object, required: true },
})

defineEmits(['confirm', 'confirm-cancel', 'retry'])

const bubbleClass = computed(() => ({
  'bubble-agent': props.message.role === 'agent',
  'bubble-user': props.message.role === 'user',
  'bubble-error': props.message.error,
}))

const rendered = computed(() => {
  if (!props.message.content) return ''
  return marked(props.message.content, { breaks: true })
})
</script>

<style scoped>
.bubble-wrapper {
  display: flex;
  margin-bottom: 14px;
}

.bubble-wrapper.user {
  justify-content: flex-end;
}

.bubble {
  max-width: 78%;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.bubble-agent {
  background: #fff;
  border: 1px solid #e5e7eb;
  color: #1f2937;
  border-bottom-left-radius: 3px;
}

.bubble-user {
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1e40af;
  border-bottom-right-radius: 3px;
}

/* Markdown 样式 */
.markdown-body :deep(p) {
  margin: 0 0 4px;
}

.markdown-body :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown-body :deep(pre) {
  background: #f3f4f6;
  border-radius: 5px;
  padding: 8px 10px;
  overflow-x: auto;
  font-size: 12px;
  margin: 6px 0;
}

.markdown-body :deep(code) {
  font-size: 12px;
  background: #f3f4f6;
  padding: 1px 4px;
  border-radius: 3px;
}

.markdown-body :deep(pre code) {
  background: none;
  padding: 0;
}

.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  padding-left: 18px;
  margin: 4px 0;
}

.markdown-body :deep(a) {
  color: #3b82f6;
}

/* 思考中动画 */
.thinking-dots {
  display: flex;
  gap: 4px;
  padding: 4px 0;
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #9ca3af;
  animation: bounce 1.2s infinite ease-in-out;
}

.dot:nth-child(2) {
  animation-delay: .15s;
}

.dot:nth-child(3) {
  animation-delay: .3s;
}

@keyframes bounce {
  0%, 80%, 100% { transform: scale(.6); }
  40% { transform: scale(1); }
}

/* 商品卡片 */
.goods-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.goods-name {
  font-weight: 600;
}

.goods-meta {
  display: flex;
  gap: 10px;
  font-size: 13px;
  color: #6b7280;
}

.goods-price {
  color: #ef4444;
  font-weight: 600;
}

/* 错误状态 */
.bubble-error {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  font-size: 12px;
  color: #ef4444;
}

.retry-btn {
  padding: 3px 10px;
  border: 1px solid #fca5a5;
  border-radius: 4px;
  background: #fef2f2;
  color: #ef4444;
  font-size: 12px;
  cursor: pointer;
}

.retry-btn:hover {
  background: #fee2e2;
}
</style>
