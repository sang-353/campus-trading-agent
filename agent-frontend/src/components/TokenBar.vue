 <template>
   <div class="login-page">
     <h1 class="title">校园淘淘 · 智能助手</h1>
     <div class="login-section">
       <label class="field">
         <span class="field-label">用户名</span>
         <input v-model.trim="userId" type="text" placeholder="学号" class="input" @keyup.enter="handleLogin" />
       </label>
       <label class="field">
         <span class="field-label">密码</span>
         <input v-model="password" type="password" placeholder="密码" class="input" @keyup.enter="handleLogin" />
       </label>
       <button class="btn-primary" :disabled="!canLogin || loading" @click="handleLogin">
         {{ loading ? '登录中…' : '登录' }}
       </button>
     </div>
     <div class="divider"><span>或者直接使用 Token</span></div>
     <div class="token-section">
       <input v-model.trim="inputToken" type="password" placeholder="粘贴 Token" class="input" @keyup.enter="handleToken" />
       <button class="btn-secondary" :disabled="!inputToken" @click="handleToken">验证</button>
     </div>
     <p v-if="error" class="error-msg">{{ error }}</p>
   </div>
 </template>

 <script setup>
 import { computed } from 'vue'
 import { ref, onMounted } from 'vue'
 import { login } from '../api/agent.js'

 const emit = defineEmits(['verified'])

 const userId = ref('')
 const password = ref('')
 const inputToken = ref('')
 const loading = ref(false)
 const error = ref('')

 const canLogin = computed(() => userId.value && password.value)

  onMounted(() => {
    const params = new URLSearchParams(window.location.search)
    const t = params.get('token')
    if (t) {
      // URL 参数传入的 token 直接通过，无需手动点击
      emit('verified', t)
      return
    }
  })

 async function handleLogin() {
   if (!canLogin.value || loading.value) return
   loading.value = true
   error.value = ''
   try {
     const data = await login(userId.value, password.value)
     if (data && data.token) {
       emit('verified', data.token)
     } else {
       error.value = '登录响应中未包含 token'
     }
   } catch (err) {
     error.value = err.message || '登录失败'
   } finally {
     loading.value = false
   }
 }

 function handleToken() {
    const t = inputToken.value
    if (!t) return

      emit('verified', t)
  }
 </script>

 <style scoped>
 .login-page {
   display: flex;
   flex-direction: column;
   align-items: center;
   justify-content: center;
   min-height: 100vh;
   background: #f3f4f6;
 }

 .title {
   font-size: 1.5rem;
   font-weight: 700;
   color: #1f2937;
   margin-bottom: 32px;
 }

 .login-section {
   display: flex;
   flex-direction: column;
   gap: 12px;
   width: 320px;
 }

 .field {
   display: flex;
   flex-direction: column;
   gap: 4px;
 }

 .field-label {
   font-size: 13px;
   color: #6b7280;
 }

 .input {
   padding: 10px 14px;
   border: 1px solid #d1d5db;
   border-radius: 6px;
   font-size: 14px;
   outline: none;
   transition: border-color .15s;
 }

 .input:focus {
   border-color: #3b82f6;
   box-shadow: 0 0 0 3px rgba(59, 130, 246, .15);
 }

 .btn-primary {
   padding: 10px 24px;
   border: none;
   border-radius: 6px;
   background: #3b82f6;
   color: #fff;
   font-size: 14px;
   cursor: pointer;
   transition: background .15s;
   margin-top: 4px;
 }

 .btn-primary:hover:not(:disabled) {
   background: #2563eb;
 }

 .btn-primary:disabled {
   opacity: .55;
   cursor: not-allowed;
 }

 .divider {
   display: flex;
   align-items: center;
   width: 320px;
   margin: 20px 0;
   color: #9ca3af;
   font-size: 12px;
 }

 .divider::before,
 .divider::after {
   content: '';
   flex: 1;
   height: 1px;
   background: #e5e7eb;
 }

 .divider span {
   padding: 0 12px;
 }

 .token-section {
   display: flex;
   gap: 8px;
   width: 320px;
 }

 .token-section .input {
   flex: 1;
 }

 .btn-secondary {
   padding: 10px 16px;
   border: 1px solid #d1d5db;
   border-radius: 6px;
   background: #fff;
   color: #374151;
   font-size: 14px;
   cursor: pointer;
   transition: background .15s, border-color .15s;
   white-space: nowrap;
 }

 .btn-secondary:hover:not(:disabled) {
   background: #f9fafb;
   border-color: #3b82f6;
 }

 .btn-secondary:disabled {
   opacity: .45;
   cursor: not-allowed;
 }

 .error-msg {
   margin-top: 12px;
   color: #ef4444;
   font-size: 13px;
 }
</style>
