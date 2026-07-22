 /**
  * Agent API 封装
  */
 import { parseSSEStream } from '../utils/sse.js'

 const BASE = '/agent'

 /**
  * 通过用户名密码登录，获取 token
  */
 export async function login(userId, password) {
   const resp = await fetch('/api/v1/campus-taotao/login', {
     method: 'POST',
     headers: { 'Content-Type': 'application/json' },
     body: JSON.stringify({ userId, password }),
   })

   const json = await resp.json()
   if (json.code !== 200) {
     throw new Error(json.msg || '登录失败')
   }
   return json.data  // { token, userInfo: { userId, name, avatar } }
 }

 /**
  * 发起对话请求，返回 SSE 事件 async generator
  */
export async function* chatStream({ message, images = [], sessionId, token }) {
  const resp = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, images, session_id: sessionId }),
  })

  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(text || `HTTP ${resp.status}`)
  }

  yield* parseSSEStream(resp)
}

/**
 * 确认/取消发布草稿，返回 SSE 事件 async generator
 */
export async function* confirmStream({ sessionId, confirmed, modifiedFields = {}, token }) {
  const resp = await fetch(`${BASE}/confirm`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      session_id: sessionId,
      confirmed,
      modified_fields: modifiedFields,
    }),
  })

  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(text || `HTTP ${resp.status}`)
  }

  yield* parseSSEStream(resp)
}
