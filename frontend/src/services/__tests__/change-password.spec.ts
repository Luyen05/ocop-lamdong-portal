import { beforeEach, describe, expect, it, vi } from 'vitest'

import { changePassword } from '@/services/auth'
import http from '@/services/http'
import { saveAccessToken } from '@/services/token'

vi.mock('@/services/http', () => ({ default: { post: vi.fn() } }))
vi.mock('@/services/token', () => ({ saveAccessToken: vi.fn() }))

describe('changePassword', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('luu token moi may chu tra ve de phien hien tai khong bi dang xuat', async () => {
    vi.mocked(http.post).mockResolvedValue({ headers: { 'x-access-token': 'token-moi' } })

    await changePassword({ current_password: 'cu', new_password: 'MatKhauMoi456' })

    expect(saveAccessToken).toHaveBeenCalledWith('token-moi')
  })

  it('khong co token moi thi giu nguyen', async () => {
    vi.mocked(http.post).mockResolvedValue({ headers: {} })

    await changePassword({ new_password: 'MatKhauMoi456' })

    expect(saveAccessToken).not.toHaveBeenCalled()
  })
})
