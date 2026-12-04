// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, AxiosHeaders } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Ref } from 'vue'

import type { User } from '@/types/auth'

const route = vi.hoisted(() => ({ query: {} as Record<string, string> }))
vi.mock('vue-router', () => ({ useRoute: () => route }))

const api = vi.hoisted(() => ({
  forgotPassword: vi.fn(),
  resetPassword: vi.fn(),
  verifyEmail: vi.fn(),
  resendVerification: vi.fn(),
}))
vi.mock('@/services/auth', () => api)

const store = vi.hoisted(() => ({
  user: null as unknown as Ref<User | null>,
  updateProfile: vi.fn(),
  refreshUser: vi.fn(),
}))
vi.mock('@/stores/auth', async () => {
  const { ref } = await import('vue')
  store.user = ref<User | null>(null)
  return { authStore: { currentUser: store.user, updateProfile: store.updateProfile, refreshUser: store.refreshUser } }
})

const stubs = {
  RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
  AuthLayout: { props: ['title', 'subtitle'], template: '<main><h1>{{ title }}</h1><slot /></main>' },
}

function apiError(status: number, code: string, message: string): AxiosError {
  return new AxiosError('lỗi', 'ERR_BAD_REQUEST', undefined, undefined, {
    status,
    statusText: '',
    data: { code, message, details: null },
    headers: {},
    config: { headers: new AxiosHeaders() },
  })
}

function makeUser(overrides: Partial<User> = {}): User {
  return {
    id: 1, email: 'khach@example.com', full_name: 'Khách', phone: null, avatar_url: null, is_active: true,
    role: 'user', has_password: true, social_providers: [], email_verified: false, email_notifications: true,
    created_at: '2026-12-01T00:00:00Z', updated_at: '2026-12-01T00:00:00Z', ...overrides,
  }
}

async function mountView(path: 'ForgotPasswordView' | 'ResetPasswordView' | 'VerifyEmailView') {
  const modules = {
    ForgotPasswordView: () => import('@/views/ForgotPasswordView.vue'),
    ResetPasswordView: () => import('@/views/ResetPasswordView.vue'),
    VerifyEmailView: () => import('@/views/VerifyEmailView.vue'),
  }
  const wrapper = mount((await modules[path]()).default, { global: { stubs } })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  route.query = {}
  vi.clearAllMocks()
})

describe('quên mật khẩu', () => {
  it('gửi email và hiện thông báo chung của máy chủ', async () => {
    api.forgotPassword.mockResolvedValue({ message: 'Nếu email này có tài khoản, chúng tôi đã gửi hướng dẫn.' })
    route.query = { email: 'khach@example.com' }
    const wrapper = await mountView('ForgotPasswordView')

    expect((wrapper.get('#forgot-email').element as HTMLInputElement).value).toBe('khach@example.com')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(api.forgotPassword).toHaveBeenCalledWith('khach@example.com')
    expect(wrapper.get('[role="status"]').text()).toContain('Nếu email này có tài khoản')
  })

  it('hiện lỗi khi gửi quá nhiều lần', async () => {
    api.forgotPassword.mockRejectedValue(apiError(429, 'TOO_MANY_EMAIL_REQUESTS', 'Bạn đã yêu cầu gửi thư quá nhiều lần.'))
    const wrapper = await mountView('ForgotPasswordView')
    await wrapper.get('#forgot-email').setValue('a@example.com')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('quá nhiều lần')
  })
})

describe('đặt mật khẩu mới', () => {
  it('thiếu mã thì mời gửi lại, không hiện biểu mẫu', async () => {
    const wrapper = await mountView('ResetPasswordView')

    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.get('[role="alert"]').text()).toContain('thiếu mã')
  })

  it('kiểm tra nhập lại rồi gửi mã và mật khẩu mới', async () => {
    api.resetPassword.mockResolvedValue({ message: 'Đã đặt mật khẩu mới.' })
    route.query = { token: 'ma-thu-nghiem' }
    const wrapper = await mountView('ResetPasswordView')

    await wrapper.get('#reset-password').setValue('MatKhauMoi456')
    await wrapper.get('#reset-confirmation').setValue('MatKhauKhac789')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.get('[role="alert"]').text()).toContain('chưa khớp')
    expect(api.resetPassword).not.toHaveBeenCalled()

    await wrapper.get('#reset-confirmation').setValue('MatKhauMoi456')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(api.resetPassword).toHaveBeenCalledWith('ma-thu-nghiem', 'MatKhauMoi456')
    expect(wrapper.get('[role="status"]').text()).toBe('Đã đặt mật khẩu mới.')
  })
})

describe('xác nhận email', () => {
  it('xác nhận ngay khi mở đường dẫn và tải lại người dùng', async () => {
    api.verifyEmail.mockResolvedValue({ message: 'Email đã được xác nhận.' })
    route.query = { token: 'ma-xac-nhan' }
    const wrapper = await mountView('VerifyEmailView')

    expect(api.verifyEmail).toHaveBeenCalledWith('ma-xac-nhan')
    expect(store.refreshUser).toHaveBeenCalled()
    expect(wrapper.get('[role="status"]').text()).toBe('Email đã được xác nhận.')
  })

  it('mã hết hạn thì báo lỗi và hướng dẫn gửi lại', async () => {
    api.verifyEmail.mockRejectedValue(apiError(400, 'INVALID_OR_EXPIRED_TOKEN', 'Đường dẫn không hợp lệ hoặc đã hết hạn.'))
    route.query = { token: 'cu' }
    const wrapper = await mountView('VerifyEmailView')

    expect(wrapper.get('[role="alert"]').text()).toContain('hết hạn')
    expect(wrapper.text()).toContain('gửi lại thư xác nhận')
  })
})

describe('EmailSettings', () => {
  async function mountSettings(user: User) {
    const { default: EmailSettings } = await import('@/components/auth/EmailSettings.vue')
    store.user.value = user
    const wrapper = mount(EmailSettings, { global: { stubs } })
    await flushPromises()
    return wrapper
  }

  it('email chưa xác nhận: gửi lại thư xác nhận', async () => {
    api.resendVerification.mockResolvedValue({ message: 'Đã gửi thư xác nhận.' })
    const wrapper = await mountSettings(makeUser())

    expect(wrapper.get('[data-testid="email-state"]').text()).toContain('chưa được xác nhận')
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="status"]').text()).toBe('Đã gửi thư xác nhận.')
  })

  it('đã xác nhận: không có nút gửi; tắt thông báo thì lưu lại', async () => {
    store.updateProfile.mockResolvedValue(makeUser({ email_notifications: false }))
    const wrapper = await mountSettings(makeUser({ email_verified: true }))

    expect(wrapper.find('button').exists()).toBe(false)
    await wrapper.get('#email-notifications').setValue(false)
    await flushPromises()
    expect(store.updateProfile).toHaveBeenCalledWith({ email_notifications: false })
    expect(wrapper.get('[role="status"]').text()).toBe('Đã tắt thư thông báo.')
  })

  it('lưu tùy chọn lỗi thì trả ô chọn về trạng thái cũ', async () => {
    store.updateProfile.mockRejectedValue(apiError(500, 'ERR', 'Máy chủ đang lỗi.'))
    const wrapper = await mountSettings(makeUser({ email_verified: true }))
    const box = wrapper.get('#email-notifications')

    await box.setValue(false)
    await flushPromises()

    expect((box.element as HTMLInputElement).checked).toBe(true)
    expect(wrapper.find('[role="alert"]').exists()).toBe(true)
  })
})
