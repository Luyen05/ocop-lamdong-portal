<script setup lang="ts">
import { CONTACT_PLACEHOLDER_NOTE, PROJECT_NOTICE, SUPPORT_CONTACT } from '@/constants/contact'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AppIcon from '@/components/ui/AppIcon.vue'
import { authStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const currentUser = authStore.currentUser
const isAuthenticated = authStore.isAuthenticated
const isMenuOpen = ref(false)
const isSearchOpen = ref(false)
const headerSearch = ref('')
const isCondensed = ref(false)

const roleLabel = computed(() => {
  const labels = {
    admin: 'Quản trị viên',
    subject: 'Chủ thể OCOP',
    user: 'Người dùng',
  }
  return currentUser.value ? labels[currentUser.value.role] : ''
})

const userInitial = computed(() => currentUser.value?.full_name.trim().charAt(0).toUpperCase() || 'U')

const publicNavigation = [
  { label: 'Trang chủ', to: '/', icon: 'home' },
  { label: 'Sản phẩm OCOP', to: '/san-pham', icon: 'package' },
  { label: 'Điểm du lịch', to: '/diem-du-lich', icon: 'map-pin' },
  { label: 'Bản đồ số', to: '/ban-do', icon: 'map' },
  { label: 'Tin tức', to: '/tin-tuc', icon: 'newspaper' },
]

const navigation = computed(() => [
  ...publicNavigation.map((item) => ({ ...item, isPublic: true })),
  ...(currentUser.value?.role === 'user' || currentUser.value?.role === 'subject'
    ? [{
        label: currentUser.value.role === 'subject' ? 'Quản lý sản phẩm' : 'Đăng ký chủ thể',
        to: currentUser.value.role === 'subject' ? '/chu-the/san-pham' : '/dang-ky-chu-the',
        icon: currentUser.value.role === 'subject' ? 'package' : 'building',
      }]
    : []),
  ...(currentUser.value?.role === 'admin'
    ? [{ label: 'Quản trị', to: '/quan-tri', icon: 'dashboard' }]
    : []),
])

// Mọi trang công khai có đúng một <main>; chuyển tiêu điểm vào đó (WCAG 2.4.1).
function skipToContent(): void {
  const main = document.querySelector('main')
  if (!main) return
  if (!main.id) main.id = 'noi-dung-chinh'
  main.setAttribute('tabindex', '-1')
  main.focus()
}

function closeMenu(): void {
  isMenuOpen.value = false
}

function closeSearch(): void {
  isSearchOpen.value = false
}

// Header thu gọn khi cuộn: ẩn thanh thông báo, hạ chiều cao. Hai ngưỡng khác nhau để không bị nháy.
function onScroll(): void {
  const y = window.scrollY
  if (!isCondensed.value && y > 96) isCondensed.value = true
  else if (isCondensed.value && y < 24) isCondensed.value = false
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') closeMenu()
}

async function submitHeaderSearch(): Promise<void> {
  const search = headerSearch.value.trim()
  await router.push({ name: 'products', query: search ? { search } : {} })
  closeMenu()
  closeSearch()
}

async function logout(): Promise<void> {
  authStore.logout()
  closeMenu()
  await router.push('/')
}

watch(() => route.fullPath, () => {
  closeMenu()
  closeSearch()
})
onMounted(() => {
  document.addEventListener('keydown', onKeydown)
  window.addEventListener('scroll', onScroll, { passive: true })
  onScroll()
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown)
  window.removeEventListener('scroll', onScroll)
})
</script>

<template>
  <a class="skip-link" href="#noi-dung-chinh" @click.prevent="skipToContent">Bỏ qua điều hướng, tới nội dung chính</a>
  <header class="site-header" :class="{ 'is-condensed': isCondensed, 'is-signed-in': isAuthenticated }">
    <div class="announcement-bar">
      <div class="site-container announcement-inner">
        <p>
          <AppIcon name="shieldCheck" :size="14" />
          {{ PROJECT_NOTICE }}
        </p>
        <span class="announcement-hotline">
          <AppIcon name="phone" :size="14" />
          Hotline {{ SUPPORT_CONTACT.phones[0].display }} ({{ CONTACT_PLACEHOLDER_NOTE }})
        </span>
      </div>
    </div>

    <div class="main-header">
      <div class="site-container header-inner">
        <RouterLink class="site-brand" to="/">
          <span class="brand-symbol">
            <img src="/assets/brand/bieu-tuong-128.png" alt="" width="44" height="44" />
          </span>
          <span class="brand-copy">
            <span class="brand-title">
              <strong>LÂM ĐỒNG OCOP</strong>
            </span>
            <span>Nông sản OCOP và du lịch nông nghiệp</span>
            <span class="visually-hidden">Về trang chủ</span>
          </span>
        </RouterLink>

        <form class="header-search" role="search" @submit.prevent="submitHeaderSearch">
          <AppIcon name="search" :size="16" />
          <input
            v-model="headerSearch"
            type="search"
            aria-label="Tìm kiếm sản phẩm"
            placeholder="Tìm sản phẩm OCOP..."
          />
        </form>

        <button
          class="search-toggle"
          type="button"
          :aria-expanded="isSearchOpen"
          aria-controls="responsive-header-search"
          aria-label="Mở hoặc đóng tìm kiếm sản phẩm"
          @click="isSearchOpen = !isSearchOpen"
        >
          <AppIcon name="search" :size="18" />
        </button>

        <button
          class="menu-toggle"
          type="button"
          :aria-expanded="isMenuOpen"
          aria-controls="main-navigation"
          aria-label="Mở hoặc đóng menu"
          @click="isMenuOpen = !isMenuOpen"
        >
          <AppIcon class="menu-icon" name="menu" :size="22" />
          <AppIcon class="account-icon" name="user" :size="20" />
        </button>

        <div id="main-navigation" class="navigation-panel" :class="{ open: isMenuOpen }">
          <nav class="main-nav" aria-label="Điều hướng chính">
            <RouterLink
              v-for="item in navigation"
              :key="item.label"
              :to="item.to"
              :class="{ 'is-public': 'isPublic' in item }"
              @click="closeMenu"
            >
              <AppIcon :name="item.icon" :size="15" />
              <span>{{ item.label }}</span>
            </RouterLink>
          </nav>

          <div v-if="isAuthenticated" class="account-actions">
            <RouterLink class="user-link" to="/tai-khoan" @click="closeMenu">
              <span class="user-avatar">{{ userInitial }}</span>
              <span class="user-copy">
                <small>{{ roleLabel }}</small>
                <strong>{{ currentUser?.full_name }}</strong>
              </span>
            </RouterLink>
            <button class="logout-button" type="button" @click="logout">
              <AppIcon name="logout" :size="14" /> <span class="logout-label">Đăng xuất</span>
            </button>
          </div>
          <div v-else class="account-actions guest-actions">
            <RouterLink to="/dang-nhap" @click="closeMenu">Đăng nhập</RouterLink>
            <RouterLink class="register-button" to="/dang-ky" @click="closeMenu">Đăng ký</RouterLink>
          </div>
        </div>
      </div>

      <form
        v-if="isSearchOpen"
        id="responsive-header-search"
        class="responsive-search site-container"
        role="search"
        @submit.prevent="submitHeaderSearch"
      >
        <AppIcon name="search" :size="17" />
        <input
          v-model="headerSearch"
          type="search"
          aria-label="Tìm kiếm sản phẩm"
          placeholder="Nhập tên sản phẩm OCOP..."
          autofocus
        />
        <button type="submit">Tìm kiếm</button>
      </form>
    </div>
  </header>
</template>

<style scoped>
.skip-link {
  position: fixed;
  z-index: 1100;
  top: var(--ocop-space-2);
  left: var(--ocop-space-2);
  padding: var(--ocop-space-2) var(--ocop-space-4);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-mist-900);
  color: var(--ocop-white);
  font-weight: 700;
  text-decoration: none;
  transform: translateY(-200%);
  transition: transform var(--ocop-duration-fast) var(--ocop-ease-out);
}

.skip-link:focus-visible {
  transform: translateY(0);
  outline: 3px solid var(--ocop-daquy-400);
  outline-offset: 2px;
}

.site-header {
  position: sticky;
  z-index: 100;
  top: 0;
  border-bottom: 1px solid var(--ocop-border);
  background: color-mix(in srgb, var(--ocop-white) 96%, transparent);
  box-shadow: 0 1px 1px color-mix(in srgb, var(--ocop-black) 5%, transparent);
  backdrop-filter: blur(14px);
}

.announcement-bar {
  min-height: 32px;
  max-height: 64px;
  overflow: hidden;
  padding: 6px 0;
  transition: max-height var(--ocop-transition), padding var(--ocop-transition), min-height var(--ocop-transition);
  background: var(--ocop-mist-950);
  color: var(--ocop-text-on-dark);
  font-size: var(--ocop-font-size-caption);
}

.announcement-bar :deep(.app-icon) {
  color: var(--ocop-daquy-300);
}

.announcement-inner,
.announcement-inner p {
  display: flex;
  align-items: center;
}

.announcement-inner {
  justify-content: space-between;
  gap: var(--ocop-space-4);
}

.announcement-hotline {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
  color: var(--ocop-text-on-dark);
  font-weight: 600;
  text-decoration: none;
}

.announcement-hotline:hover {
  color: var(--ocop-white);
  text-decoration: underline;
}

.announcement-inner p {
  gap: var(--ocop-space-2);
  margin: 0;
  color: var(--ocop-text-on-dark);
  font-weight: 500;
}




.main-header {
  background: var(--ocop-card);
}

.site-header.is-condensed {
  box-shadow: 0 8px 24px color-mix(in srgb, var(--ocop-mist-950) 10%, transparent);
}

.site-header.is-condensed .announcement-bar {
  min-height: 0;
  max-height: 0;
  padding-block: 0;
}

.site-header.is-condensed .header-inner {
  min-height: 60px;
}

.site-header.is-condensed .brand-symbol {
  width: 38px;
  height: 38px;
}

/* Màn hình thấp (laptop có thang hiển thị 125-150%): bỏ dải thông báo, thu gọn đầu trang để nhường chỗ cho nội dung. */
@media (max-height: 760px) and (min-width: 768px) {
  .announcement-bar {
    display: none;
  }

  .header-inner {
    min-height: 60px;
  }

  .brand-symbol {
    width: 38px;
    height: 38px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .announcement-bar,
  .header-inner,
  .brand-symbol {
    transition: none;
  }
}

.header-inner {
  position: relative;
  display: flex;
  min-height: 72px;
  transition: min-height var(--ocop-transition);
  align-items: center;
  gap: var(--ocop-space-4);
}

.site-brand,
.user-link {
  display: inline-flex;
  align-items: center;
  color: var(--ocop-navy);
  text-decoration: none;
}

.site-brand {
  min-width: 248px;
  gap: var(--ocop-space-3);
}

.brand-symbol {
  display: grid;
  width: 46px;
  height: 46px;
  flex: 0 0 auto;
  place-items: center;
}

.brand-symbol img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.brand-copy {
  display: grid;
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-small);
  font-weight: 500;
  line-height: 16px;
}

.brand-title {
  display: flex;
  align-items: center;
  gap: 6px;
}

.brand-title strong {
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-body-lg);
  letter-spacing: -0.4px;
}


.header-search {
  position: relative;
  display: none;
  min-width: 0;
  flex: 1 1 180px;
  max-width: 220px;
}

.search-toggle {
  display: inline-flex;
  width: 44px;
  height: 44px;
  margin-left: auto;
  padding: 0;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-card);
  color: var(--ocop-primary-900);
}

.responsive-search {
  display: grid;
  padding-block: 10px;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 9px;
  border-top: 1px solid var(--ocop-border-soft);
}

.responsive-search input {
  min-width: 0;
  height: 44px;
  padding: var(--ocop-space-2) var(--ocop-space-3);
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  outline: 0;
}

.responsive-search input:focus {
  border-color: var(--ocop-primary-500);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ocop-primary-700) 12%, transparent);
}

.responsive-search button {
  min-height: 44px;
  padding: var(--ocop-space-2) 14px;
  border: 0;
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-primary-700);
  color: var(--ocop-white);
  font-size: var(--ocop-font-size-caption);
  font-weight: 700;
}

.header-search .app-icon {
  position: absolute;
  top: 50%;
  left: 12px;
  transform: translateY(-50%);
  color: var(--ocop-slate);
}

.header-search input {
  width: 100%;
  height: 40px;
  padding: 6px var(--ocop-space-3) 6px 36px;
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  outline: 0;
  background: color-mix(in srgb, var(--ocop-surface-muted) 82%, transparent);
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-caption);
}

.header-search input:focus {
  border-color: var(--ocop-primary-500);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ocop-primary-700) 12%, transparent);
}

.navigation-panel,
.main-nav,
.account-actions,
.user-copy {
  display: flex;
  align-items: center;
}

.navigation-panel {
  min-width: 0;
  flex: 1;
  justify-content: flex-end;
  gap: var(--ocop-space-2);
}

.main-nav {
  gap: 2px;
}

.main-nav a {
  display: flex;
  min-width: 64px;
  min-height: 40px;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 7px var(--ocop-space-2);
  border: 1px solid transparent;
  border-radius: var(--ocop-radius-sm);
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-small);
  font-weight: 650;
  line-height: 14px;
  text-align: center;
  text-decoration: none;
  white-space: nowrap;
}

.main-nav a:hover {
  background: var(--ocop-mist-50);
  color: var(--ocop-primary-900);
}

.main-nav a.router-link-exact-active,
.main-nav a.router-link-active:not([href="/"]) {
  background: var(--ocop-mist-100);
  box-shadow: inset 0 -3px 0 var(--ocop-daquy-400);
  color: var(--ocop-mist-800);
  font-weight: 750;
}

.account-actions {
  flex: 0 0 auto;
  gap: 6px;
}

/* Tách nhóm tài khoản khỏi menu chính bằng vạch ngăn. */
@media (min-width: 1200px) {
  .account-actions {
    margin-left: var(--ocop-space-2);
    padding-left: var(--ocop-space-3);
    border-left: 1px solid var(--ocop-border);
  }
}

.menu-toggle .account-icon {
  display: none;
}

.user-link {
  max-width: 160px;
  gap: var(--ocop-space-2);
  padding: 5px var(--ocop-space-2);
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-surface);
}

.user-avatar {
  display: grid;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 50%;
  background: var(--ocop-primary-700);
  color: var(--ocop-white);
  font-size: var(--ocop-font-size-caption);
  font-weight: 800;
}

.user-copy {
  min-width: 0;
  flex-direction: column;
  align-items: flex-start;
  /* Đủ cao để dấu tiếng Việt không bị cắt khi chữ viết hoa nằm trong khung overflow: hidden. */
  line-height: 1.4;
}

.user-copy small,
.user-copy strong {
  overflow: hidden;
  max-width: 104px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-copy small {
  color: var(--ocop-text-tertiary);
  font-size: var(--ocop-font-size-caption);
  text-transform: uppercase;
}

.user-copy strong {
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-caption);
}

.logout-button,
.guest-actions a {
  border: 0;
  background: transparent;
  color: var(--ocop-primary-900);
  font-size: var(--ocop-font-size-caption);
  font-weight: 700;
  text-decoration: none;
}

.logout-button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px;
}

.guest-actions .register-button {
  display: inline-flex;
  min-height: 40px;
  align-items: center;
  padding: var(--ocop-space-2) var(--ocop-space-3);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-primary-700);
  color: var(--ocop-white);
}

.menu-toggle {
  display: none;
  width: 44px;
  height: 44px;
  margin-left: auto;
  padding: 0;
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-card);
  align-items: center;
  justify-content: center;
  color: var(--ocop-primary-950);
}

/* Màn hình rộng: menu chỉ có chữ như thiết kế; icon giữ lại trong menu thu gọn. */
@media (min-width: 1200px) {
  .main-nav :deep(.app-icon) {
    display: none;
  }
}

@media (min-width: 1320px) {
  .header-search {
    display: block;
  }

  .search-toggle,
  .responsive-search {
    display: none;
  }
}

/* Đã đăng nhập: menu có thêm mục theo vai trò và khối tài khoản, ô tìm kiếm thu thành nút để menu không xuống dòng. */
@media (min-width: 1200px) {
  .site-header.is-signed-in .header-search {
    display: none;
  }

  .site-header.is-signed-in .search-toggle {
    display: inline-flex;
  }

  .site-header.is-signed-in .responsive-search {
    display: grid;
  }
}

/* Máy tính hẹp khi đã đăng nhập: ẩn dòng phụ của thương hiệu, khối tài khoản chỉ còn biểu tượng (chữ vẫn đọc được bằng trình đọc màn hình). */
@media (min-width: 1200px) and (max-width: 1439.98px) {
  .site-header.is-signed-in .site-brand {
    min-width: 0;
  }

  .site-header.is-signed-in .brand-copy > span:not(.brand-title),
  .site-header.is-signed-in .user-copy,
  .site-header.is-signed-in .logout-label {
    position: absolute;
    overflow: hidden;
    width: 1px;
    height: 1px;
    clip-path: inset(50%);
    white-space: nowrap;
  }

  .site-header.is-signed-in .user-link,
  .site-header.is-signed-in .logout-button {
    min-width: 44px;
    min-height: 44px;
    justify-content: center;
  }
}

@media (max-width: 1199.98px) {
  .announcement-inner p {
    overflow: hidden;
    max-width: 58%;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .menu-toggle {
    display: inline-flex;
    margin-left: 0;
  }

  .navigation-panel {
    position: absolute;
    top: calc(100% + 1px);
    right: 0;
    left: 0;
    display: none;
    max-height: calc(100vh - 96px);
    align-items: stretch;
    padding: var(--ocop-space-4);
    overflow-y: auto;
    border-bottom: 1px solid var(--ocop-border);
    background: var(--ocop-card);
    box-shadow: 0 18px 30px color-mix(in srgb, var(--ocop-neutral-900) 12%, transparent);
  }

  .navigation-panel.open,
  .main-nav {
    display: grid;
  }

  .navigation-panel.open {
    gap: var(--ocop-space-3);
  }

  .main-nav {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .main-nav a {
    justify-content: flex-start;
    padding: 10px var(--ocop-space-3);
    text-align: left;
  }

  .account-actions {
    justify-content: flex-end;
    padding-top: var(--ocop-space-3);
    border-top: 1px solid var(--ocop-border);
  }
}

@media (max-width: 767.98px) {
  .announcement-bar {
    min-height: 24px;
    padding: 5px 0;
  }

  .announcement-inner {
    justify-content: center;
  }

  /* Điện thoại: giữ dòng ghi rõ đây là đồ án; số liên hệ đã có ở chân trang. */
  .announcement-inner p {
    max-width: 100%;
    font-size: var(--ocop-font-size-caption);
    text-align: center;
    white-space: normal;
  }

  .announcement-hotline {
    display: none;
  }


  .header-inner {
    min-height: 62px;
  }

  .site-brand {
    min-width: 0;
  }

  .brand-symbol {
    width: 36px;
    height: 36px;
  }

  .brand-title strong {
    font-size: 14px;
  }

  .brand-copy > span:last-child {
    display: none;
  }

  .responsive-search {
    width: min(calc(100% - 2rem), var(--ocop-container));
    grid-template-columns: auto minmax(0, 1fr);
  }

  .responsive-search button {
    grid-column: 1 / -1;
  }

  /* Điện thoại: điều hướng chính đã có ở thanh dưới, menu ở header chỉ còn tài khoản và mục theo vai trò. */
  .main-nav a.is-public {
    display: none;
  }

  .main-nav {
    grid-template-columns: 1fr;
  }

  .menu-toggle .menu-icon {
    display: none;
  }

  .menu-toggle .account-icon {
    display: inline-flex;
  }
}
</style>
