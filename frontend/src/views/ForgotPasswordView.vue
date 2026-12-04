<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'

import AuthLayout from '@/components/auth/AuthLayout.vue'
import { getApiErrorMessage } from '@/services/api-error'
import { forgotPassword } from '@/services/auth'

const route = useRoute()
const email = ref(typeof route.query.email === 'string' ? route.query.email : '')
const isSubmitting = ref(false)
const errorMessage = ref('')
const sentMessage = ref('')

async function submit(): Promise<void> {
  if (isSubmitting.value) return
  errorMessage.value = ''
  isSubmitting.value = true
  try {
    sentMessage.value = (await forgotPassword(email.value)).message
  } catch (error) {
    errorMessage.value = getApiErrorMessage(error, 'Không gửi được yêu cầu. Vui lòng thử lại.')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout title="Quên mật khẩu" subtitle="Nhập email đã đăng ký, chúng tôi gửi đường dẫn đặt mật khẩu mới.">
    <div v-if="sentMessage" class="d-grid gap-3">
      <div class="alert alert-success mb-0" role="status">{{ sentMessage }}</div>
      <p class="mb-0 text-secondary">Đường dẫn có hiệu lực 30 phút. Chưa thấy thư thì kiểm tra cả mục thư rác.</p>
      <button class="btn btn-outline-secondary" type="button" @click="sentMessage = ''">Gửi lại cho email khác</button>
    </div>

    <form v-else class="d-grid gap-3" @submit.prevent="submit">
      <div v-if="errorMessage" class="alert alert-danger py-2 mb-0" role="alert">{{ errorMessage }}</div>
      <div>
        <label class="form-label fw-semibold" for="forgot-email">Email</label>
        <input
          id="forgot-email"
          v-model.trim="email"
          class="form-control form-control-lg"
          type="email"
          autocomplete="email"
          placeholder="ban@example.com"
          required
        />
      </div>
      <button class="btn btn-success btn-lg" type="submit" :disabled="isSubmitting">
        {{ isSubmitting ? 'Đang gửi...' : 'Gửi đường dẫn đặt lại' }}
      </button>
    </form>

    <p class="mb-0 mt-3 text-center">
      <RouterLink class="fw-semibold text-success" to="/dang-nhap">Quay lại đăng nhập</RouterLink>
    </p>
  </AuthLayout>
</template>
