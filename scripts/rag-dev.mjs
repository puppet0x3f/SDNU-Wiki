import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createServer as tcpServer } from 'node:net'
import { setTimeout as pause } from 'node:timers/promises'
import { pathToFileURL } from 'node:url'
import { createServer } from 'vite'

const host = '127.0.0.1'
async function freePort(port) {
  const socket = tcpServer().listen(port, host)
  await once(socket, 'listening')
  const available = socket.address().port
  await new Promise((resolve) => socket.close(resolve))
  return available
}

// Browser tests use ephemeral ports and own their backend, never an existing dev server.
export async function start({ test = false, fixture } = {}) {
  const apiPort = await freePort(test ? 0 : Number(process.env.RAG_API_PORT || 8765))
  const port = test ? 0 : Number(process.env.RAG_WEB_PORT || 5173)
  process.env.RAG_API_PORT = String(apiPort)
  process.env.VITE_RAG_ENABLED = 'true'
  const args = test
    ? ['-m', 'tests_rag.serve', String(apiPort), ...(fixture ? [fixture] : [])]
    : ['-m', 'uvicorn', 'rag.api:app', '--host', host, '--port', String(apiPort), '--no-access-log']
  const backend = spawn('.venv-rag/bin/python', args, { stdio: 'inherit' })
  const ended = once(backend, 'exit')
  let web
  async function stopBackend() {
    if (backend.exitCode === null && !backend.killed) backend.kill('SIGTERM')
    await ended
  }
  async function stop() {
    await Promise.all([web?.close(), stopBackend()])
  }
  try {
    const endpoint = 'http://' + host + ':' + apiPort + '/api/rag/v1/readyz'
    for (let retry = 0; ; retry++) {
      if (backend.exitCode !== null || retry > 100) throw Error('检索服务启动失败，请检查本地索引和端口')
      if (
        await fetch(endpoint)
          .then((r) => r.ok)
          .catch(() => false)
      )
        break
      await pause(100)
    }
    web = await createServer({
      server: { host, port: port || (await freePort(0)), strictPort: true, hmr: !test },
      logLevel: test ? 'silent' : 'info',
    })
    await web.listen()
    const url = web.resolvedUrls.local[0]
    return { url, stopBackend, stop }
  } catch (e) {
    await stop()
    throw e
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const server = await start()
  console.log('SDNU Wiki 资料问答  ' + server.url + '#/ask')
  for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => server.stop())
}
