import Echo from 'laravel-echo'
import Pusher from 'pusher-js'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../../api/access'

// Una sola lectura en curso. Si Reverb avisa durante la consulta, volver a leer al terminar.
export function useQueue<T>(online: boolean, waiter: number | null, refresh: () => Promise<void>) {
  const [data, setData] = useState<T>()
  const [live, setLive] = useState(false)
  const [failed, setFailed] = useState(false)
  const trigger = useRef<() => void>(() => {})
  const reload = useCallback(() => trigger.current(), [])

  useEffect(() => {
    if (!online) { setLive(false); return }
    let alive = true
    let reading = false
    let dirty = false
    let echo: Echo<'reverb'> | undefined
    let reconnect: number | undefined
    let poll: number
    let wait = 1000
    const channel = waiter ? 'atencion.' + waiter : 'cocina'

    async function read() {
      if (!alive || document.hidden) return
      if (reading) { dirty = true; return }
      reading = true
      try {
        const result = await api<T>(waiter ? 'cocina/avisos' : 'cocina')
        if (alive) { setData(result); setFailed(false) }
      } catch (e) {
        if (!alive) return
        setFailed(true)
        if ([401, 403, 419].includes((e as ApiError).status)) {
          setData(undefined)
          void refresh()
        }
      } finally {
        reading = false
        if (dirty) { dirty = false; void read() }
      }
    }

    function frequency(connected: boolean) {
      setLive(connected)
      clearInterval(poll)
      poll = window.setInterval(read, connected ? 15000 : 3000)
    }

    function disconnect() {
      const previous = echo
      echo = undefined
      previous?.disconnect()
    }

    function retry() {
      if (!alive || reconnect !== undefined) return
      frequency(false)
      reconnect = window.setTimeout(() => {
        reconnect = undefined
        void connect()
      }, Math.min(15000, wait + Math.random() * 200))
      wait = Math.min(15000, wait * 2)
      disconnect()
    }

    async function connect() {
      if (!alive || document.hidden) return
      try {
        const { key } = await api<{ key: string }>('canales/conexion')
        if (!alive || document.hidden || echo) return
        const socket = new Echo<'reverb'>({
          broadcaster: 'reverb', key, Pusher, wsHost: location.hostname, wssPort: Number(location.port || 443),
          forceTLS: true, enabledTransports: ['ws', 'wss'], enableStats: false,
          channelAuthorization: {
            customHandler({ channelName, socketId }, callback) {
              api<{ auth: string }>(waiter ? 'canales/atencion' : 'canales/cocina', 'POST',
                { channel_name: channelName, socket_id: socketId })
                .then(result => callback(null, result), err => callback(err, null))
            },
          },
        })
        echo = socket
        const lost = () => { if (echo === socket) retry() }
        socket.connector.pusher.connection.bind('state_change', ({ current }: { current: string }) => {
          if (current !== 'connected' && current !== 'connecting') lost()
        })
        socket.connector.pusher.connection.bind('error', lost)
        const stream = socket.private(channel)
        stream.subscribed(() => {
          if (!alive || echo !== socket) return
          wait = 1000
          frequency(true)
          void read()
        })
        stream.error(lost)
        stream.listen('.pedido.resuelto', read)
        if (!waiter) stream.listen('.pedido.enviado', read)
      } catch { retry() }
    }

    function visibility() {
      clearTimeout(reconnect)
      reconnect = undefined
      disconnect()
      frequency(false)
      if (!document.hidden) { void read(); void connect() }
    }

    trigger.current = read
    visibility()
    document.addEventListener('visibilitychange', visibility)
    return () => {
      alive = false
      clearInterval(poll)
      clearTimeout(reconnect)
      disconnect()
      document.removeEventListener('visibilitychange', visibility)
    }
  }, [online, waiter, refresh])

  return { data, live, reload, failed }
}
