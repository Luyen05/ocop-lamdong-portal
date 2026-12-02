/**
 * Cache ngắn trong bộ nhớ cho các lời gọi API công khai chỉ đọc (danh sách, bộ lọc, bản đồ, tin tức).
 *
 * - Cùng một lời gọi trong thời hạn thì dùng lại kết quả, không gọi lại máy chủ.
 * - Hai nơi cùng gọi một lúc chỉ tạo một request (dùng chung lời hứa đang chạy).
 * - Lỗi không được lưu: lần gọi sau thử lại.
 * - Mỗi nơi nhận một bản sao, nên việc sắp xếp hay sửa mảng tại chỗ không làm hỏng dữ liệu đã lưu.
 * - Mọi thao tác ghi thành công (POST, PUT, PATCH, DELETE) xóa toàn bộ cache, xem services/http.ts.
 *
 * KHÔNG dùng cho trang chi tiết (mỗi lần mở tăng lượt xem), dữ liệu theo người dùng, quản trị và chủ thể.
 */

export const API_CACHE_TTL_MS = 30_000
const MAX_ENTRIES = 100

interface Entry {
  expiresAt: number
  promise: Promise<unknown>
}

const entries = new Map<string, Entry>()

function copyOf<T>(value: T): T {
  return typeof structuredClone === 'function' ? structuredClone(value) : (JSON.parse(JSON.stringify(value)) as T)
}

export function cacheKey(name: string, params?: unknown): string {
  return `${name}:${JSON.stringify(params ?? null)}`
}

export function cachedGet<T>(key: string, load: () => Promise<T>, ttlMs: number = API_CACHE_TTL_MS): Promise<T> {
  const now = Date.now()
  const hit = entries.get(key)
  if (hit && hit.expiresAt > now) return (hit.promise as Promise<T>).then(copyOf)

  const promise = load()
  entries.set(key, { expiresAt: now + ttlMs, promise })
  promise.catch(() => {
    if (entries.get(key)?.promise === promise) entries.delete(key)
  })
  while (entries.size > MAX_ENTRIES) {
    const oldest = entries.keys().next().value
    if (oldest === undefined) break
    entries.delete(oldest)
  }
  return promise.then(copyOf)
}

export function clearApiCache(): void {
  entries.clear()
}
