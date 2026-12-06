<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { CheckIcon } from '@heroicons/vue/20/solid';
import type { components } from '@/api/allauth';
import AccountLayout from '@/layouts/AccountLayout.vue';
import ConfirmModal from '@/components/ConfirmModal.vue';
import { useAppStore } from '@/stores/app';
import { authApi, parseAllauthErrors } from '../api';
import { ApiError } from '../../utils/api';
import { showToast } from '../../composables/useToast';

type EmailAddress = components['schemas']['EmailAddress'];
type RowAction = 'primary' | 'resend' | 'remove';

const appStore = useAppStore();
const emails = ref<EmailAddress[]>([]);
const initialLoading = ref(true);
const newEmail = ref('');
const addErrors = ref<Record<string, string[]>>({});
const adding = ref(false);
const activeAction = ref<{ email: string; action: RowAction } | null>(null);
const confirmRef = ref<InstanceType<typeof ConfirmModal> | null>(null);

const busy = computed(() => adding.value || activeAction.value !== null);

const sortedEmails = computed(() =>
  [...emails.value].sort((a, b) => Number(b.primary) - Number(a.primary) || Number(b.verified) - Number(a.verified)),
);

const hasVerifiedEmail = computed(() => emails.value.some((e) => e.verified));

function canMakePrimary(addr: EmailAddress): boolean {
  return !addr.primary && (addr.verified || !hasVerifiedEmail.value);
}

function canResendVerification(addr: EmailAddress): boolean {
  return !addr.verified;
}

function canRemove(addr: EmailAddress): boolean {
  return !addr.primary && emails.value.length > 1;
}

function isBusy(email: string, action: RowAction): boolean {
  return activeAction.value?.email === email && activeAction.value?.action === action;
}

function toastError(err: unknown, fallback = 'An error occurred.') {
  const parsed = err instanceof ApiError && err.data ? parseAllauthErrors(err.data) : {};
  const messages = [
    ...(parsed.non_field_errors || []),
    ...Object.entries(parsed)
      .filter(([k]) => k !== 'non_field_errors')
      .flatMap(([, v]) => v),
  ];
  showToast(messages.length ? messages.join(' ') : fallback, 'error');
}

async function loadEmails() {
  try {
    const data = await authApi.listEmails();
    emails.value = data.data;
  } catch {
    // Silently fail
  } finally {
    initialLoading.value = false;
  }
}

onMounted(loadEmails);

async function makePrimary(email: string) {
  activeAction.value = { email, action: 'primary' };
  try {
    await authApi.setPrimaryEmail(email);
    if (appStore.user) {
      appStore.setUser({ ...appStore.user, email });
    }
    showToast('Primary email updated.');
    await loadEmails();
  } catch (err) {
    toastError(err);
  } finally {
    activeAction.value = null;
  }
}

async function resendVerification(email: string) {
  activeAction.value = { email, action: 'resend' };
  try {
    await authApi.resendVerification(email);
    showToast('Verification email sent.');
  } catch (err) {
    if (err instanceof ApiError && err.response.status === 403) {
      showToast('A verification email was sent recently. Please wait a few minutes before trying again.', 'error');
    } else {
      toastError(err);
    }
  } finally {
    activeAction.value = null;
  }
}

async function removeEmail(email: string) {
  const confirmed = await confirmRef.value?.confirm(`Remove ${email} from your account?`, 'Remove Email Address');
  if (!confirmed) return;
  activeAction.value = { email, action: 'remove' };
  try {
    await authApi.removeEmail(email);
    showToast('Email removed.');
    await loadEmails();
  } catch (err) {
    toastError(err);
  } finally {
    activeAction.value = null;
  }
}

async function addEmail() {
  const email = newEmail.value.trim();
  if (!email) return;
  adding.value = true;
  addErrors.value = {};
  try {
    await authApi.addEmail(email);
    newEmail.value = '';
    showToast('Email added. Check your inbox for a verification link.');
    await loadEmails();
  } catch (err) {
    const data = err instanceof ApiError ? err.data : null;
    const parsed = data ? parseAllauthErrors(data) : {};
    addErrors.value = parsed;
    if (parsed.non_field_errors?.length || !data) {
      showToast(parsed.non_field_errors?.join(' ') || 'An error occurred.', 'error');
    }
  } finally {
    adding.value = false;
  }
}
</script>

<template>
  <AccountLayout>
    <div v-if="initialLoading" class="text-sm text-gray-500 dark:text-gray-400">Loading…</div>

    <ul
      v-else-if="sortedEmails.length"
      class="divide-y divide-gray-200 rounded-lg border border-gray-200 bg-white dark:divide-gray-700 dark:border-gray-700 dark:bg-gray-900"
    >
      <li
        v-for="addr in sortedEmails"
        :key="addr.email"
        class="flex flex-col gap-3 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between"
      >
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span class="truncate text-sm font-medium text-gray-900 dark:text-white">
              {{ addr.email }}
            </span>
            <span
              v-if="addr.primary"
              class="inline-flex items-center rounded-full bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-700 dark:bg-blue-900/40 dark:text-blue-300"
            >
              Primary
            </span>
          </div>
          <div class="mt-1 flex items-center gap-1 text-xs">
            <template v-if="addr.verified">
              <CheckIcon class="h-3.5 w-3.5 text-green-600 dark:text-green-400" aria-hidden="true" />
              <span class="text-gray-500 dark:text-gray-400">Verified</span>
            </template>
            <span
              v-else
              class="inline-flex items-center rounded-full bg-yellow-100 px-2 py-0.5 font-medium text-yellow-800 dark:bg-yellow-900/40 dark:text-yellow-300"
            >
              Unverified
            </span>
          </div>
        </div>

        <div
          v-if="canResendVerification(addr) || canMakePrimary(addr) || canRemove(addr)"
          class="flex shrink-0 flex-wrap items-center gap-2"
        >
          <button
            v-if="canResendVerification(addr)"
            type="button"
            :disabled="busy"
            class="cursor-pointer rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200 dark:hover:bg-gray-700"
            @click="resendVerification(addr.email)"
          >
            {{ isBusy(addr.email, 'resend') ? 'Sending…' : 'Resend Verification' }}
          </button>
          <button
            v-if="canMakePrimary(addr)"
            type="button"
            :disabled="busy"
            class="cursor-pointer rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200 dark:hover:bg-gray-700"
            @click="makePrimary(addr.email)"
          >
            {{ isBusy(addr.email, 'primary') ? 'Updating…' : 'Make Primary' }}
          </button>
          <button
            v-if="canRemove(addr)"
            type="button"
            :disabled="busy"
            class="cursor-pointer rounded-md px-3 py-1.5 text-xs font-medium text-red-600 transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50 dark:text-red-400 dark:hover:bg-red-950/30"
            @click="removeEmail(addr.email)"
          >
            {{ isBusy(addr.email, 'remove') ? 'Removing…' : 'Remove' }}
          </button>
        </div>
      </li>
    </ul>

    <div
      v-else
      class="rounded-lg border border-yellow-200 bg-yellow-50 px-4 py-3 text-sm text-yellow-800 dark:border-yellow-900/60 dark:bg-yellow-950/30 dark:text-yellow-200"
    >
      You don't have any email addresses set up. Add one below to receive notifications and reset your password.
    </div>

    <form class="mt-6" @submit.prevent="addEmail">
      <label for="new-email" class="block text-sm font-medium text-gray-900 dark:text-white"> Add Email Address </label>
      <div class="mt-2 flex items-start gap-2.5">
        <div class="min-w-0 flex-1">
          <input
            id="new-email"
            v-model="newEmail"
            type="email"
            autocomplete="email"
            placeholder="name@example.com"
            :aria-invalid="addErrors.email?.length ? 'true' : undefined"
            :aria-describedby="addErrors.email?.length ? 'new-email-errors' : undefined"
            class="block w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 shadow-sm placeholder:text-gray-400 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 dark:border-gray-600 dark:bg-gray-800 dark:text-white dark:placeholder:text-gray-500"
          />
          <div v-if="addErrors.email?.length" id="new-email-errors">
            <p v-for="err in addErrors.email" :key="err" class="mt-1 text-sm text-red-600 dark:text-red-400">
              {{ err }}
            </p>
          </div>
        </div>
        <button
          type="submit"
          :disabled="busy"
          class="shrink-0 cursor-pointer rounded-lg border border-transparent bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {{ adding ? 'Adding…' : 'Add' }}
        </button>
      </div>
    </form>

    <ConfirmModal ref="confirmRef" />
  </AccountLayout>
</template>
