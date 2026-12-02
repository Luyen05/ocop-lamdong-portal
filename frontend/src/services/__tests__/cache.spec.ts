import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { API_CACHE_TTL_MS, cacheKey, cachedGet, clearApiCache } from '@/services/cache'

describe('cachedGet', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    clearApiCache()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('dung lai ket qua trong thoi han, khong goi lai may chu', async () => {
    const load = vi.fn().mockResolvedValue({ items: [1, 2] })
    const key = cacheKey('products', { page: 1 })

    expect(await cachedGet(key, load)).toEqual({ items: [1, 2] })
    expect(await cachedGet(key, load)).toEqual({ items: [1, 2] })
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('goi lai khi het han', async () => {
    const load = vi.fn().mockResolvedValue('du lieu')
    await cachedGet('k', load)
    vi.advanceTimersByTime(API_CACHE_TTL_MS + 1)
    await cachedGet('k', load)

    expect(load).toHaveBeenCalledTimes(2)
  })

  it('hai noi goi cung luc chi tao mot request', async () => {
    let resolve!: (value: string) => void
    const load = vi.fn(
      () =>
        new Promise<string>((done) => {
          resolve = done
        }),
    )
    const first = cachedGet('k', load)
    const second = cachedGet('k', load)
    resolve('xong')

    expect(await Promise.all([first, second])).toEqual(['xong', 'xong'])
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('khong luu loi, lan sau thu lai', async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error('mat mang')).mockResolvedValueOnce('ok')

    await expect(cachedGet('k', load)).rejects.toThrow('mat mang')
    expect(await cachedGet('k', load)).toBe('ok')
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('moi noi nhan ban sao, sua tai cho khong lam hong du lieu da luu', async () => {
    const load = vi.fn().mockResolvedValue({ items: [3, 1, 2] })
    const first = await cachedGet<{ items: number[] }>('k', load)
    first.items.sort()
    first.items.push(99)
    const second = await cachedGet<{ items: number[] }>('k', load)

    expect(second.items).toEqual([3, 1, 2])
  })

  it('clearApiCache bo het du lieu da luu', async () => {
    const load = vi.fn().mockResolvedValue('du lieu')
    await cachedGet('k', load)
    clearApiCache()
    await cachedGet('k', load)

    expect(load).toHaveBeenCalledTimes(2)
  })

  it('khoa khac nhau khong dung chung', async () => {
    const load = vi.fn((value: string) => Promise.resolve(value))

    expect(await cachedGet(cacheKey('products', { page: 1 }), () => load('a'))).toBe('a')
    expect(await cachedGet(cacheKey('products', { page: 2 }), () => load('b'))).toBe('b')
  })
})
