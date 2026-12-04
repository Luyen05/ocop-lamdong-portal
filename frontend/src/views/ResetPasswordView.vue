<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import AuthLayout from '@/components/auth/AuthLayout.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import { getApiErrorMessage } from '@/services/api-error'
import { resetPassword } from '@/services/auth'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, getPasswordStrength } from '@/utils/password'

const route = useRoute()
const token = typeof route.query.token === 'string' ? route.query.token : ''
const password = ref('')
const confirmation = ref('')
const showPassword = ref(false)
const isSubmitting = ref(false)
const errorMessage = ref('')
const doneMessage = ref('')
const strength = computed(() => getPasswordStrength(password.value))

async function submit(): Promise<void> {
  if (isSubmitting.value) return
  errorMessage.value = ''
  if (password.value.length < PASSWORD_MIN_LENGTH) {
    errorMessage.value = `Mật khẩu mới cần ít nhất ${PASSWORD_MIN_LENGTH} ký tự.`
    return
  }
  if (password.value !== confirmation.value) {
    errorMessage.value = 'Mật khẩu nhập lại chưa khớp.'
    return
  }
  isSubmitting.value = true
  try {
    doneMessage.value = (await resetPassword(token, password.value)).message
  } catch (error) {
    errorMessage.value = getApiErrorMessage(error, 'Không đặt được mật khẩu. Vui lòng thử lại.')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout title="Đặt mật khẩu mới" subtitle="Chọn mật khẩu mới cho tài khoản của bạn.">
    <div v-if="!token" class="d-grid gap-3">
      <div class="alert alert-warning mb-0" role="alert">Đường dẫn thiếu mã xác thực. Hãy yêu cầu gửi lại thư.</div>
      <RouterLink class="btn btn-success btn-lg" to="/quen-mat-khau">Gửi lại đường dẫn</RouterLink>
    </div>

    <div v-else-if="doneMessage" class="d-grid gap-3">
      <div class="alert alert-success mb-0" role="status">{{ doneMessage }}</div>
      <RouterLink class="btn btn-success btn-lg" to="/dang-nhap">Đăng nhập</RouterLink>
    </div>

    <form v-else class="d-grid gap-3" novalidate @submit.prevent="submit">
      <div v-if="errorMessage" class="alert alert-danger py-2 mb-0" role="alert">
        {{ errorMessage }}
        <RouterLink class="d-block mt-1" to="/quen-mat-khau">Yêu cầu đường dẫn mới</RouterLink>
      </div>
      <div>
        <label class="form-label fw-semibold" for="reset-password">Mật khẩu mới</label>
        <div class="input-group input-group-lg">
          <input
            id="reset-password"
            v-model="password"
            class="form-control"
            :type="showPassword ? 'text' : 'password'"
            autocomplete="new-password"
            :maxlength="PASSWORD_MAX_LENGTH"
            aria-describedby="reset-password-hint"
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
        <div id="reset-password-hint" class="form-text">
          Ít nhất {{ PASSWORD_MIN_LENGTH }} ký tự. Độ mạnh: {{ strength.label }}
        </div>
      </div>
      <div>
        <label class="form-label fw-semibold" for="reset-confirmation">Nhập lại mật khẩu mới</label>
        <input
          id="reset-confirmation"
          v-model="confirmation"
          class="form-control form-control-lg"
          :type="showPassword ? 'text' : 'password'"
          autocomplete="new-password"
          :maxlength="PASSWORD_MAX_LENGTH"
          required
        />
      </div>
      <button class="btn btn-success btn-lg" type="submit" :disabled="isSubmitting">
        {{ isSubmitting ? 'Đang lưu...' : 'Đặt mật khẩu mới' }}
      </button>
    </form>
  </AuthLayout>
</template>

<style scoped>
.password-toggle {
  display: inline-grid;
  min-width: 48px;
  place-items: center;
}
</style>
