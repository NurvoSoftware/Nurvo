import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { connect, disconnect, sendMessage } from '@/services/wsService'
import { useChatStore } from '@/stores/chatStore'

class FakeWebSocket {
  static OPEN = 1
  static instances: FakeWebSocket[] = []

  readonly url: string
  readyState = FakeWebSocket.OPEN
  sent: string[] = []
  onopen: (() => void) | null = null
  onmessage: ((event: MessageEvent) => void) | null = null
  onclose: (() => void) | null = null
  onerror: ((event: Event) => void) | null = null

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(data: string): void {
    this.sent.push(data)
  }

  close(): void {
    this.onclose?.()
  }
}

describe('wsService', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    FakeWebSocket.instances = []
    vi.stubGlobal('WebSocket', FakeWebSocket)
    Object.defineProperty(window, 'location', {
      value: {
        protocol: 'http:',
        host: 'localhost:5173',
      },
      writable: true,
    })
  })

  it('connects directly to the FastAPI chat path and sends activity on open', () => {
    connect('session-123')

    const socket = FakeWebSocket.instances[0]!
    expect(socket.url).toBe('ws://localhost:5173/api/chat/session-123')

    socket.onopen?.()

    expect(socket.sent).toEqual([
      JSON.stringify({ type: 'activity', kind: 'connection_resumed' }),
    ])

    disconnect()
  })

  it('sends a sentence for several targets as one frame', () => {
    connect('session-123')
    const socket = FakeWebSocket.instances[0]!
    socket.sent = []

    sendMessage(['patient', 'family_1'], '請問哪裡痛？')

    expect(socket.sent).toEqual([
      JSON.stringify({ type: 'nurse_message', targets: ['patient', 'family_1'], content: '請問哪裡痛？' }),
    ])

    disconnect()
  })

  it('clears typing and exposes server errors when an NPC response fails', () => {
    connect('session-123')

    const socket = FakeWebSocket.instances[0]!
    const chatStore = useChatStore()
    chatStore.setTyping('family_0')

    socket.onmessage?.({
      data: JSON.stringify({ type: 'error', message: 'NPC 回應暫時無法產生，請稍後再試。' }),
    } as MessageEvent)

    expect(chatStore.typingIndicator).toBeNull()
    expect(chatStore.errorMessage).toBe('NPC 回應暫時無法產生，請稍後再試。')

    disconnect()
  })

  it('keeps a failed reply visible when the next person in a group answers', () => {
    connect('session-123')

    const socket = FakeWebSocket.instances[0]!
    const chatStore = useChatStore()

    socket.onmessage?.({
      data: JSON.stringify({ type: 'error', message: '家屬1 暫時無法回應，請稍後再試。' }),
    } as MessageEvent)
    socket.onmessage?.({
      data: JSON.stringify({ type: 'npc_message', sender: 'family_1', content: '好', message_id: 'm2', elapsed_seconds: 3 }),
    } as MessageEvent)

    expect(chatStore.errorMessage).toBe('家屬1 暫時無法回應，請稍後再試。')

    disconnect()
  })

  it('attaches async TTS audio to the matching NPC message', () => {
    connect('session-123')

    const socket = FakeWebSocket.instances[0]!
    const chatStore = useChatStore()

    socket.onmessage?.({
      data: JSON.stringify({
        type: 'npc_message',
        message_id: 'npc-1',
        sender: 'patient',
        content: '我這裡很痛',
        elapsed_seconds: 3,
      }),
    } as MessageEvent)

    socket.onmessage?.({
      data: JSON.stringify({
        type: 'npc_audio',
        message_id: 'npc-1',
        audio_base64: 'audio',
      }),
    } as MessageEvent)

    expect(chatStore.messages[0]?.audio_base64).toBe('audio')

    disconnect()
  })
})
