// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import AppHeader from '@/components/AppHeader.vue'
import { authStore } from '@/stores/auth'

const pushMock = vi.hoisted(() => vi.fn())

vi.mock('@/stores/auth', async () => {
  const { computed, ref } = await import('vue')
  const currentUser = ref<unknown>(null)
  return {
    authStore: { currentUser, isAuthenticated: computed(() => currentUser.value !== null), logout: vi.fn() },
  }
})
// Kho thật chỉ cho đọc; bản giả cho phép gán người dùng đang đăng nhập.
const signedInUser = authStore.currentUser as unknown as { value: { full_name: string; role: string } | null }

vi.mock('vue-router', () => ({
  useRoute: () => ({ fullPath: '/' }),
  useRouter: () => ({ push: pushMock }),
}))

describe('AppHeader', () => {
  beforeEach(() => {
    pushMock.mockReset()
    signedInUser.value = null
  })

  it('danh dau header da dang nhap de thu gon va van giu chu Dang xuat', () => {
    const stubs = { RouterLink: { props: ['to'], template: '<a><slot /></a>' } }
    const guest = mount(AppHeader, { global: { stubs } })
    expect(guest.get('header').classes()).not.toContain('is-signed-in')
    expect(guest.get('.announcement-bar').text()).toContain('Đồ án học tập')
    guest.unmount()

    signedInUser.value = { full_name: 'Chủ thể thử', role: 'subject' }
    const signedIn = mount(AppHeader, { global: { stubs } })
    expect(signedIn.get('header').classes()).toContain('is-signed-in')
    expect(signedIn.get('.logout-button').text()).toBe('Đăng xuất')
    expect(signedIn.get('.main-nav').text()).toContain('Quản lý sản phẩm')
    signedIn.unmount()
  })

  it('mo o tim kiem responsive va chuyen den trang san pham', async () => {
    const wrapper = mount(AppHeader, {
      global: {
        stubs: {
          RouterLink: { props: ['to'], template: '<a><slot /></a>' },
        },
      },
    })

    const toggle = wrapper.get('button[aria-controls="responsive-header-search"]')
    expect(toggle.attributes('aria-expanded')).toBe('false')

    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')

    await wrapper.get('.responsive-search input').setValue('  cà phê  ')
    await wrapper.get('.responsive-search').trigger('submit')
    await flushPromises()

    expect(pushMock).toHaveBeenCalledWith({ name: 'products', query: { search: 'cà phê' } })
    wrapper.unmount()
  })
})
