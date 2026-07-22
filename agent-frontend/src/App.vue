 <template>
   <TokenBar v-if="!token" @verified="handleVerified" />
   <ChatPanel v-else :token="token" />
 </template>

 <script setup>
 import { ref, onMounted } from 'vue'
 import TokenBar from './components/TokenBar.vue'
 import ChatPanel from './components/ChatPanel.vue'

 const token = ref('')

 function handleVerified(t) {
   localStorage.setItem('agent_token', t)
   token.value = t
 }

 onMounted(() => {
   const saved = localStorage.getItem('agent_token')
   if (saved) token.value = saved
 })
 </script>

<style>
*,
*::before,
*::after {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
  font-size: 14px;
  color: #1f2937;
  background: #f9fafb;
  -webkit-font-smoothing: antialiased;
}

#app {
  height: 100%;
}
</style>
