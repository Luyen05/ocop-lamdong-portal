<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AuthLayout from '@/components/auth/AuthLayout.vue'
import SocialLoginButtons from '@/components/auth/SocialLoginButtons.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import { resolvePostLoginTarget } from '@/router/access'
import { getApiErrorMessage } from '@/services/api-error'
import { authStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()

const email = ref(typeof route.query.email === 'string' ? route.query.email : '')
const password = ref('')
const showPassword = ref(false)
const isSubmitting = ref(false)
const errorMessage = ref('')
const wasRegistered = route.query.registered === '1'
const sessionExpired = route.query.expired === '1'
const accountLocked = route.query.locked === '1'

async function submit(): Promise<void> {
  if (isSubmitting.value) return

  errorMessage.value = ''
  isSubmitting.value = true
  try {
    const user = await authStore.login({ email: email.value, password: password.value })
    await router.push(resolvePostLoginTarget(user.role, route.query.redirect))
  } catch (error) {
    errorMessage.value = getApiErrorMessage(
      error,
      'Không thể đăng nhập. Vui lòng kiểm tra lại thông tin.',
    )
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout title="Đăng nhập" subtitle="Dùng tài khoản OCOP Lâm Đồng của bạn.">
    <form class="d-grid gap-3" @submit.prevent="submit">
      <div v-if="wasRegistered" class="alert alert-success py-2" role="status">
        Tạo tài khoản thành công. Bạn có thể đăng nhập ngay, rồi xác nhận email trong trang Tài khoản.
      </div>
      <div v-if="accountLocked" class="alert alert-danger py-2" role="alert">
        Tài khoản của bạn đã bị quản trị viên khóa. Vui lòng liên hệ quản trị viên nếu cần hỗ trợ.
      </div>
      <div v-if="sessionExpired" class="alert alert-warning py-2" role="status">
        Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.
      </div>

      <div v-if="errorMessage" class="alert alert-danger py-2" role="alert">
        {{ errorMessage }}
      </div>

      <div>
        <label class="form-label fw-semibold" for="login-email">Email</label>
        <input
          id="login-email"
          v-model.trim="email"
          class="form-control form-control-lg"
          type="email"
          autocomplete="email"
          placeholder="ban@example.com"
          required
        />
      </div>

      <div>
        <div class="password-label-row">
          <label class="form-label fw-semibold mb-0" for="login-password">Mật khẩu</label>
          <RouterLink class="forgot-link" :to="{ path: '/quen-mat-khau', query: email ? { email } : {} }">
            Quên mật khẩu?
          </RouterLink>
        </div>
        <div class="input-group input-group-lg">
          <input
            id="login-password"
            v-model="password"
            class="form-control"
            :type="showPassword ? 'text' : 'password'"
            autocomplete="current-password"
            placeholder="Nhập mật khẩu"
            required
          />
          <button
            class="btn btn-outline-secondary password-toggle"
            type="button"
            :aria-label="showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'"
            :aria-pressed="showPassword"
            @click="showPassword = !showPassword"
          >
            <AppIcon :name="showPassword ? 'eyeSlash' : 'eye'" :size="18" />
          </button>
        </div>
      </div>

      <button class="btn btn-success btn-lg mt-2" type="submit" :disabled="isSubmitting">
        <span
          v-if="isSubmitting"
          class="spinner-border spinner-border-sm me-2"
          aria-hidden="true"
        />
        {{ isSubmitting ? 'Đang đăng nhập...' : 'Đăng nhập' }}
      </button>

      <SocialLoginButtons class="mt-2" :redirect="route.query.redirect" />

      <p class="mb-0 mt-2 text-center text-secondary">
        Chưa có tài khoản?
        <RouterLink class="fw-semibold text-success" to="/dang-ky">Đăng ký ngay</RouterLink>
      </p>
    </form>
  </AuthLayout>
</template>

<style scoped>
.password-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--ocop-space-2);
}

.forgot-link {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
}

.password-toggle {
  display: inline-grid;
  min-width: 48px;
  place-items: center;
}
</style>
