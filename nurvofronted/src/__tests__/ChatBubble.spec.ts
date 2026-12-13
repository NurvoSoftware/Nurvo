import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import ChatBubble from '@/components/game/ChatBubble.vue'
import type { ChatMessage } from '@/types/game'

vi.mock('@/services/audioService', () => ({
  decodeAndPlay: vi.fn(),
}))

function timeShownFor(elapsedSeconds: number): string {
  const message: ChatMessage = {
    id: 'm1',
    sender: 'patient',
    content: '好痛',
    timestamp: new Date().toISOString(),
    elapsed_seconds: elapsedSeconds,
    is_interjection: false,
  }
  return mount(ChatBubble, { props: { message } }).find('.bubble-time').text()
}

describe('ChatBubble time', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('shows whole seconds when the server sends a fraction', () => {
    // The server rounds to 0.1 s; 61.3 % 60 is 1.2999999999999972 in floating point.
    expect(timeShownFor(61.3)).toBe('01:01')
    expect(timeShownFor(23.8)).toBe('00:23')
  })

  it('shows zero and whole minutes as mm:ss', () => {
    expect(timeShownFor(0)).toBe('00:00')
    expect(timeShownFor(120)).toBe('02:00')
  })
})
