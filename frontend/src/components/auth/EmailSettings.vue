<script setup lang="ts">
import { computed, ref } from 'vue'

import { getApiErrorMessage } from '@/services/api-error'
import { resendVerification } from '@/services/auth'
import { authStore } from '@/stores/auth'

const user = authStore.currentUser
const verified = computed(() => user.value?.email_verified === true)
const wantsNotifications = computed(() => user.value?.email_notifications !== false)
const isSending = ref(false)
const isSaving = ref(false)
const message = ref('')
const errorMessage = ref('')

async function resend(): Promise<void> {
  if (isSending.value) return
  isSending.value = true
  message.value = ''
  errorMessage.value = ''
  try {
    message.value = (await resendVerification()).message
  } catch (error) {
    errorMessage.value = getApiErrorMessage(error, 'Không gửi được thư xác nhận. Vui lòng thử lại.')
  } finally {
    isSending.value = false
  }
}

async function toggle(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const next = input.checked
  isSaving.value = true
  message.value = ''
  errorMessage.value = ''
  try {
    await authStore.updateProfile({ email_notifications: next })
    message.value = next ? 'Đã bật thư thông báo.' : 'Đã tắt thư thông báo.'
  } catch (error) {
    input.checked = !next
    errorMessage.value = getApiErrorMessage(error, 'Không lưu được tùy chọn. Vui lòng thử lại.')
  } finally {
    isSaving.value = false
  }
}
</script>

<template>
  <section v-if="user" class="email-settings" aria-labelledby="email-settings-title" data-testid="email-settings">
    <h2 id="email-settings-title" class="h4 mb-1">Email và thông báo</h2>
    <p class="mb-3 text-secondary">{{ user.email }}</p>

    <div v-if="errorMessage" class="alert alert-danger" role="alert">{{ errorMessage }}</div>
    <div v-if="message" class="alert alert-success" role="status">{{ message }}</div>

    <p v-if="verified" class="email-state is-verified" data-testid="email-state">Email đã được xác nhận.</p>
    <div v-else class="email-unverified">
      <p class="email-state" data-testid="email-state">
        Email chưa được xác nhận. Bạn vẫn dùng được tài khoản, nhưng chưa nhận được thư thông báo.
      </p>
      <button class="ocop-btn-ghost email-resend" type="button" :disabled="isSending" @click="resend">
        {{ isSending ? 'Đang gửi...' : 'Gửi thư xác nhận' }}
      </button>
    </div>

    <label class="email-toggle" for="email-notifications">
      <input
        id="email-notifications"
        class="form-check-input"
        type="checkbox"
        :checked="wantsNotifications"
        :disabled="isSaving"
        @change="toggle"
      />
      <span>Gửi email cho tôi khi có kết quả duyệt hồ sơ, sản phẩm, địa điểm hoặc đánh giá</span>
    </label>
  </section>
</template>

<style scoped>
.email-state {
  margin: 0 0 var(--ocop-space-2);
  color: var(--ocop-text-secondary);
}

.email-state.is-verified {
  color: var(--ocop-success);
  font-weight: var(--ocop-font-weight-semibold);
}

.email-unverified {
  margin-bottom: var(--ocop-space-2);
}

.email-resend {
  min-height: 44px;
}

.email-toggle {
  display: flex;
  min-height: 44px;
  margin-top: var(--ocop-space-2);
  align-items: center;
  gap: var(--ocop-space-2);
  cursor: pointer;
}
</style>
