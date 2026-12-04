<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import AuthLayout from '@/components/auth/AuthLayout.vue'
import { getApiErrorMessage } from '@/services/api-error'
import { verifyEmail } from '@/services/auth'
import { authStore } from '@/stores/auth'

const route = useRoute()
const token = typeof route.query.token === 'string' ? route.query.token : ''
const state = ref<'checking' | 'done' | 'failed'>('checking')
const message = ref('')

onMounted(async () => {
  if (!token) {
    state.value = 'failed'
    message.value = 'Đường dẫn thiếu mã xác thực.'
    return
  }
  try {
    message.value = (await verifyEmail(token)).message
    state.value = 'done'
    try {
      await authStore.refreshUser()
    } catch {
      // Đã xác nhận thành công; thông tin tài khoản sẽ cập nhật ở lần tải sau.
    }
  } catch (error) {
    message.value = getApiErrorMessage(error, 'Không xác nhận được email. Vui lòng thử lại.')
    state.value = 'failed'
  }
})
</script>

<template>
  <AuthLayout title="Xác nhận email" subtitle="Hoàn tất xác nhận địa chỉ email của tài khoản.">
    <div class="d-grid gap-3">
      <p v-if="state === 'checking'" class="mb-0" role="status">Đang xác nhận...</p>
      <div v-else-if="state === 'done'" class="alert alert-success mb-0" role="status">{{ message }}</div>
      <template v-else>
        <div class="alert alert-danger mb-0" role="alert">{{ message }}</div>
        <p class="mb-0 text-secondary">Đăng nhập rồi vào trang Tài khoản để gửi lại thư xác nhận.</p>
      </template>
      <RouterLink v-if="state !== 'checking'" class="btn btn-success btn-lg" to="/tai-khoan">Đến trang Tài khoản</RouterLink>
    </div>
  </AuthLayout>
</template>
