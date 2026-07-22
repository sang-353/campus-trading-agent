<template>
  <div class="confirm-card">
    <div class="card-header">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
      <span>请确认发布草稿</span>
    </div>

    <div class="fields">
      <label v-for="field in fields" :key="field.key" class="field">
        <span class="field-label">{{ field.label }}</span>
        <input
          v-if="field.type === 'text'"
          v-model="form[field.key]"
          type="text"
          class="field-input"
        />
        <input
          v-else-if="field.type === 'number'"
          v-model.number="form[field.key]"
          type="number"
          step="0.01"
          min="0"
          class="field-input"
        />
        <textarea
          v-else-if="field.type === 'textarea'"
          v-model="form[field.key]"
          class="field-input field-textarea"
          rows="3"
        />
        <select v-else-if="field.type === 'select'" v-model="form[field.key]" class="field-input">
          <option v-for="opt in field.options" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
        </select>
      </label>
    </div>

    <div class="actions">
      <button class="btn-cancel" @click="$emit('cancel')">取消</button>
      <button class="btn-confirm" @click="$emit('confirm', { ...form })">确认发布</button>
    </div>
  </div>
</template>

<script setup>
import { reactive, computed, watch } from 'vue'

const props = defineProps({
  interruptData: { type: Object, default: () => ({}) },
})

defineEmits(['confirm', 'cancel'])

// 后端 publish_draft 字段 → 前端展示标签和控件类型
const fieldMeta = {
  name:          { label: '商品标题', type: 'text' },
  desc:          { label: '商品描述', type: 'textarea' },
  price:         { label: '价格（元）', type: 'number' },
  category_name: { label: '商品分类', type: 'text' },
  exchange_addr: { label: '交易地址', type: 'text' },
  remark:        { label: '备注',     type: 'textarea' },
  purpose:       { label: '转让原因', type: 'text' },
}

// 中断数据格式: { type: "confirm_draft", draft: {...} }
const draft = computed(() => props.interruptData?.draft || {})

const fields = computed(() => {
  const d = draft.value
  const result = []
  for (const [key, meta] of Object.entries(fieldMeta)) {
    if (key in d) {
      result.push({ key, ...meta })
    }
  }
  return result
})

const form = reactive({})

// 当 interrupt 到达时同步草稿字段到表单
watch(draft, (newDraft) => {
  // 清除旧字段
  Object.keys(form).forEach(k => delete form[k])
  // 载入新草稿
  Object.assign(form, newDraft)
}, { immediate: true })
</script>

<style scoped>
.confirm-card {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #f9fafb;
  padding: 14px;
  max-width: 380px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #374151;
  margin-bottom: 12px;
}

.fields {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.field-label {
  font-size: 12px;
  color: #6b7280;
}

.field-input {
  padding: 7px 10px;
  border: 1px solid #d1d5db;
  border-radius: 5px;
  font-size: 13px;
  outline: none;
  background: #fff;
  transition: border-color .15s;
}

.field-input:focus {
  border-color: #3b82f6;
}

.field-textarea {
  resize: vertical;
  min-height: 60px;
}

.actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  justify-content: flex-end;
}

.btn-cancel,
.btn-confirm {
  padding: 7px 16px;
  border: none;
  border-radius: 5px;
  font-size: 13px;
  cursor: pointer;
  transition: background .15s;
}

.btn-cancel {
  background: #e5e7eb;
  color: #374151;
}

.btn-cancel:hover {
  background: #d1d5db;
}

.btn-confirm {
  background: #3b82f6;
  color: #fff;
}

.btn-confirm:hover {
  background: #2563eb;
}
</style>
