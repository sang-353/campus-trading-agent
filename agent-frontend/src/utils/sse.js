/**
 * SSE 流解析器
 * 将 fetch ReadableStream 解析为 async generator，逐条产出 SSE 事件。
 */
export async function* parseSSEStream(response) {
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      let current = {}

      for (const line of lines) {
        if (line.startsWith('event: ')) {
          current.event = line.slice(7).replace(/\r$/, '').trim()
        } else if (line.startsWith('data: ')) {
          const v = line.slice(6).replace(/\r$/, '')
          current.data = current.data !== undefined ? current.data + '\n' + v : v
        } else if (line.trim() === '') {
          if (current.data !== undefined) {
            yield current
          }
          current = {}
        }
      }
    }

    // flush 最后残留
    if (buffer.startsWith('data: ')) {
      yield { data: buffer.slice(6) }
    } else if (buffer.trim() && current.data !== undefined) {
      yield current
    }
  } finally {
    reader.releaseLock()
  }
}
