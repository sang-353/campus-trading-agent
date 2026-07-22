<template>
  <div class="image-uploader">
    <div v-if="images.length" class="preview-list">
      <div v-for="(img, i) in images" :key="i" class="preview-item">
        <img :src="img" class="thumb" />
        <button class="remove-btn" @click="remove(i)" title="删除">×</button>
      </div>
    </div>
    <label class="upload-trigger" title="上传图片（支持拖拽和粘贴）">
      <input
        ref="fileInput"
        type="file"
        accept="image/*"
        multiple
        class="file-input"
        @change="onFiles"
      />
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
    </label>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  images: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:images'])

const fileInput = ref(null)

function remove(index) {
  const next = [...props.images]
  next.splice(index, 1)
  emit('update:images', next)
}

function onFiles(e) {
  const files = Array.from(e.target.files)
  processFiles(files)
  if (fileInput.value) fileInput.value.value = ''
}

function processFiles(files) {
  files.forEach((file) => {
    if (!file.type.startsWith('image/')) return
    compressImage(file).then((b64) => {
      emit('update:images', [...props.images, b64])
    })
  })
}

function compressImage(file) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => {
      const img = new Image()
      img.onload = () => {
        const maxW = 800
        let w = img.width
        let h = img.height
        if (w > maxW) {
          h = Math.round((h * maxW) / w)
          w = maxW
        }
        const canvas = document.createElement('canvas')
        canvas.width = w
        canvas.height = h
        const ctx = canvas.getContext('2d')
        ctx.drawImage(img, 0, 0, w, h)
        resolve(canvas.toDataURL('image/jpeg', 0.7))
      }
      img.src = reader.result
    }
    reader.readAsDataURL(file)
  })
}

function onPaste(e) {
  const items = e.clipboardData?.items
  if (!items) return
  const files = []
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      files.push(item.getAsFile())
    }
  }
  if (files.length) processFiles(files)
}

function onDrop(e) {
  e.preventDefault()
  const files = Array.from(e.dataTransfer.files).filter((f) => f.type.startsWith('image/'))
  if (files.length) processFiles(files)
}

function onDragOver(e) {
  e.preventDefault()
}

onMounted(() => {
  document.addEventListener('paste', onPaste)
  document.addEventListener('drop', onDrop)
  document.addEventListener('dragover', onDragOver)
})

onUnmounted(() => {
  document.removeEventListener('paste', onPaste)
  document.removeEventListener('drop', onDrop)
  document.removeEventListener('dragover', onDragOver)
})
</script>

<style scoped>
.image-uploader {
  display: flex;
  align-items: center;
  gap: 8px;
}

.preview-list {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.preview-item {
  position: relative;
  width: 48px;
  height: 48px;
  border-radius: 6px;
  overflow: hidden;
  border: 1px solid #e5e7eb;
}

.thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.remove-btn {
  position: absolute;
  top: 0;
  right: 0;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 0 6px 0 4px;
  background: rgba(0, 0, 0, .55);
  color: #fff;
  font-size: 12px;
  line-height: 18px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.upload-trigger {
  width: 48px;
  height: 48px;
  border: 2px dashed #d1d5db;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #9ca3af;
  transition: border-color .15s, color .15s;
  flex-shrink: 0;
}

.upload-trigger:hover {
  border-color: #3b82f6;
  color: #3b82f6;
}

.file-input {
  display: none;
}
</style>
