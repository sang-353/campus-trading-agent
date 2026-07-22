<template>
  <div class="chat-panel">
    <!-- 快捷按钮 -->
    <div class="quick-actions">
      <button class="quick-btn" @click="setQuick('publish')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
        发布商品
      </button>
      <button class="quick-btn" @click="setQuick('search')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        找东西
      </button>
      <button class="quick-btn" @click="setQuick('help')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        帮助
      </button>
    </div>

    <!-- 消息列表 -->
    <div ref="msgList" class="msg-list">
      <div v-if="messages.length === 0" class="empty-hint">
        <p>你好！我可以帮你：</p>
        <ul>
          <li>上传图片，智能生成商品草稿并发布</li>
          <li>搜索校园淘淘上的商品</li>
          <li>查看你的交易记录和收藏</li>
          <li>解答平台规则问题</li>
        </ul>
      </div>

      <MessageBubble
        v-for="msg in messages"
        :key="msg.id"
        :message="msg"
        @confirm="handleConfirm"
        @confirm-cancel="handleConfirmCancel"
        @retry="handleRetry(msg)"
      />
    </div>

    <!-- 输入区域 -->
    <div class="input-area">
      <ImageUploader v-model:images="images" />
      <div class="input-row">
        <textarea
          ref="inputEl"
          v-model="inputText"
          class="msg-input"
          placeholder="输入消息…"
          rows="1"
          :disabled="loading"
          @keydown.enter.exact.prevent="send"
          @input="autoResize"
        />
        <button
          class="send-btn"
          :disabled="!canSend || loading"
          @click="send"
        >
          <svg v-if="!loading" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
          <span v-else class="spinner"></span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, watch, computed, onMounted } from 'vue'
import { chatStream, confirmStream } from '../api/agent.js'
import MessageBubble from './MessageBubble.vue'
import ImageUploader from './ImageUploader.vue'

const props = defineProps({
  token: { type: String, default: '' },
})

const messages = reactive([])
const inputText = ref('')
const images = ref([])
const loading = ref(false)
const sessionId = ref('')
const msgList = ref(null)
const inputEl = ref(null)

const canSend = computed(() => {
  return inputText.value.trim() || images.value.length > 0
})

let msgIdCounter = 0
function nextMsgId() {
  return `msg-${++msgIdCounter}-${Date.now()}`
}

function generateSessionId() {
  return `sess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function scrollToBottom() {
  nextTick(() => {
    if (msgList.value) {
      msgList.value.scrollTop = msgList.value.scrollHeight
    }
  })
}

function autoResize() {
  nextTick(() => {
    const el = inputEl.value
    if (el) {
      el.style.height = 'auto'
      el.style.height = Math.min(el.scrollHeight, 120) + 'px'
    }
  })
}

const quickTexts = {
  publish: '我想发布一个商品',
  search: '帮我搜索商品',
  help: '校园淘淘有哪些规则需要了解？',
}

function setQuick(type) {
  inputText.value = quickTexts[type] || ''
  nextTick(() => {
    inputEl.value?.focus()
    autoResize()
  })
}

async function send() {
  const text = inputText.value.trim()
  const imgs = [...images.value]
  if (!text && !imgs.length) return
  if (loading.value) return

  inputText.value = ''
  images.value = []

  const userMsg = {
    id: nextMsgId(),
    role: 'user',
    content: text || '[图片消息]',
    type: 'text',
    timestamp: Date.now(),
  }
  messages.push(userMsg)
  scrollToBottom()

  // 创建思考中占位消息
  messages.push({
    id: nextMsgId(),
    role: 'agent',
    content: '',
    type: 'thinking',
    timestamp: Date.now(),
  })
  // 从 reactive 数组取回 Proxy 引用，后续修改才能触发响应式
  const agentMsg = messages[messages.length - 1]
  scrollToBottom()

  loading.value = true

  try {
    const sid = sessionId.value || generateSessionId()
    if (!sessionId.value) sessionId.value = sid

    let receivedText = false

    for await (const event of chatStream({
      message: text,
      images: imgs,
      sessionId: sid,
      token: props.token,
    })) {
      if (event.event === 'interrupt') {
        // 解析中断数据
        let interruptData = {}
        try {
          interruptData = JSON.parse(event.data)
        } catch {
          interruptData = { raw: event.data }
        }
        agentMsg.type = 'confirm'
        agentMsg.interruptData = interruptData
      } else if (event.data) {
        if (!receivedText) {
          agentMsg.type = 'text'
          receivedText = true
        }
        agentMsg.content += event.data
      }
      scrollToBottom()
    }
  } catch (err) {
    agentMsg.error = err.message || '请求失败'
    if (agentMsg.type === 'thinking' && !agentMsg.content) {
      agentMsg.content = '[请求失败]'
      agentMsg.type = 'text'
    }
  } finally {
    if (agentMsg.type === 'thinking') {
      agentMsg.type = 'text'
    }
    loading.value = false
    scrollToBottom()
  }
}

// 确认发布草稿
async function handleConfirm(modifiedFields) {
  // 找到最后一条 agent 的 confirm 消息
  const confirmMsg = [...messages].reverse().find(
    (m) => m.role === 'agent' && m.type === 'confirm'
  )
  if (!confirmMsg) return

  // 添加用户确认消息
  const userMsg = {
    id: nextMsgId(),
    role: 'user',
    content: '已确认发布',
    type: 'text',
    timestamp: Date.now(),
  }
  messages.push(userMsg)
  scrollToBottom()

  messages.push({
    id: nextMsgId(),
    role: 'agent',
    content: '',
    type: 'thinking',
    timestamp: Date.now(),
  })
  const agentMsg = messages[messages.length - 1]
  scrollToBottom()

  loading.value = true

  try {
    let receivedText = false
    for await (const event of confirmStream({
      sessionId: sessionId.value,
      confirmed: true,
      modifiedFields,
      token: props.token,
    })) {
      if (event.event === 'interrupt') {
        let interruptData = {}
        try {
          interruptData = JSON.parse(event.data)
        } catch {
          interruptData = { raw: event.data }
        }
        agentMsg.type = 'confirm'
        agentMsg.interruptData = interruptData
      } else if (event.data) {
        if (!receivedText) {
          agentMsg.type = 'text'
          receivedText = true
        }
        agentMsg.content += event.data
      }
      scrollToBottom()
    }
  } catch (err) {
    agentMsg.error = err.message || '请求失败'
    if (agentMsg.type === 'thinking') {
      agentMsg.content = '[请求失败]'
      agentMsg.type = 'text'
    }
  } finally {
    if (agentMsg.type === 'thinking') {
      agentMsg.type = 'text'
    }
    loading.value = false
    scrollToBottom()
  }
}

// 取消发布
function handleConfirmCancel() {
  const userMsg = {
    id: nextMsgId(),
    role: 'user',
    content: '已取消发布',
    type: 'text',
    timestamp: Date.now(),
  }
  messages.push(userMsg)

  // 通知后端取消（best-effort，不阻塞）
  confirmStream({
    sessionId: sessionId.value,
    confirmed: false,
    token: props.token,
  }).next().catch(() => {})

  scrollToBottom()
}

// 重试
async function handleRetry(msg) {
  // 找到该错误消息之前的最后一条用户消息
  const idx = messages.indexOf(msg)
  if (idx < 1) return
  const prevMsg = messages[idx - 1]
  if (prevMsg.role !== 'user') return

  // 移除错误消息
  messages.splice(idx, 1)

  // 添加新的思考中消息并重新发送
  messages.push({
    id: nextMsgId(),
    role: 'agent',
    content: '',
    type: 'thinking',
    timestamp: Date.now(),
  })
  const agentMsg = messages[messages.length - 1]
  scrollToBottom()

  loading.value = true

  try {
    let receivedText = false
    const sid = sessionId.value
    for await (const event of chatStream({
      message: prevMsg.content === '[图片消息]' ? '' : prevMsg.content,
      images: [],
      sessionId: sid,
      token: props.token,
    })) {
      if (event.event === 'interrupt') {
        let interruptData = {}
        try { interruptData = JSON.parse(event.data) } catch { interruptData = { raw: event.data } }
        agentMsg.type = 'confirm'
        agentMsg.interruptData = interruptData
      } else if (event.data) {
        if (!receivedText) { agentMsg.type = 'text'; receivedText = true }
        agentMsg.content += event.data
      }
      scrollToBottom()
    }
  } catch (err) {
    agentMsg.error = err.message || '请求失败'
    if (agentMsg.type === 'thinking') {
      agentMsg.content = '[请求失败]'
      agentMsg.type = 'text'
    }
  } finally {
    if (agentMsg.type === 'thinking') agentMsg.type = 'text'
    loading.value = false
    scrollToBottom()
  }
}

// 监听 images 变化，当用户上传图片后聚焦输入框
watch(images, () => {
  if (images.value.length > 0) {
    nextTick(() => inputEl.value?.focus())
  }
})
</script>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 860px;
  margin: 0 auto;
  background: #fff;
}

/* 快捷按钮 */
.quick-actions {
  display: flex;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid #f3f4f6;
  flex-shrink: 0;
}

.quick-btn {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 6px 14px;
  border: 1px solid #e5e7eb;
  border-radius: 20px;
  background: #f9fafb;
  color: #374151;
  font-size: 13px;
  cursor: pointer;
  transition: background .15s, border-color .15s;
}

.quick-btn:hover {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #2563eb;
}

/* 消息列表 */
.msg-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
}

.empty-hint {
  text-align: center;
  color: #9ca3af;
  font-size: 14px;
  margin-top: 60px;
}

.empty-hint p {
  margin-bottom: 10px;
  color: #6b7280;
}

.empty-hint ul {
  display: inline-block;
  text-align: left;
  padding-left: 20px;
  line-height: 1.8;
}

/* 输入区域 */
.input-area {
  padding: 10px 16px 14px;
  border-top: 1px solid #f3f4f6;
  flex-shrink: 0;
}

.input-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  margin-top: 8px;
}

.msg-input {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.5;
  outline: none;
  resize: none;
  font-family: inherit;
  transition: border-color .15s;
  max-height: 120px;
}

.msg-input:focus {
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, .12);
}

.send-btn {
  width: 40px;
  height: 40px;
  border: none;
  border-radius: 8px;
  background: #3b82f6;
  color: #fff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background .15s;
}

.send-btn:hover:not(:disabled) {
  background: #2563eb;
}

.send-btn:disabled {
  opacity: .45;
  cursor: not-allowed;
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, .3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin .6s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
