<script setup lang="ts">
import PasswordSettings from '@/components/auth/PasswordSettings.vue'
import { authStore } from '@/stores/auth'

const user = authStore.currentUser
</script>

<template>
  <main class="password-page py-5">
    <div class="container password-container">
      <RouterLink class="password-back" to="/tai-khoan">← Quay lại hồ sơ</RouterLink>
      <h1 class="mt-2 mb-1">Mật khẩu và bảo mật</h1>
      <p class="text-secondary mb-4">Đổi mật khẩu đăng nhập của tài khoản.</p>

      <PasswordSettings class="password-card" />

      <p v-if="user && user.has_password !== false" class="password-help">
        Không nhớ mật khẩu hiện tại?
        <RouterLink :to="{ path: '/quen-mat-khau', query: { email: user.email } }">Đặt lại qua email</RouterLink>
      </p>
    </div>
  </main>
</template>

<style scoped>
.password-page {
  min-height: calc(100vh - 4.5rem);
  background: var(--ocop-surface-muted);
}

.password-container {
  max-width: 46rem;
}

.password-back {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
}

h1 {
  color: var(--ocop-primary-950);
}

.password-card {
  padding: var(--ocop-space-4);
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-lg);
  background: var(--ocop-card);
}

.password-help {
  margin-top: var(--ocop-space-3);
}
</style>
