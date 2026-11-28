<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRoute, useRouter, RouterLink } from 'vue-router';
import type { components } from '@/api/schema';
import { useAppStore } from '@/stores/app';
import { api, ApiError, parseErrors, unwrap } from '@/utils/api';
import { sentencePeriod } from '@/utils/format';
import AuthLayout from '@/layouts/AuthLayout.vue';

const route = useRoute();
const router = useRouter();
const appStore = useAppStore();

const loading = ref(true);
const submitting = ref(false);
const invite = ref<components['schemas']['PublicInviteOut'] | null>(null);
const error = ref('');
const result = ref<'accepted' | 'declined' | ''>('');

function inviteKeyParams() {
  return { params: { path: { key: String(route.params.key) } } };
}

async function loadInvite() {
  try {
    invite.value = await unwrap(api.GET('/api/invite-by-key/{key}/', inviteKeyParams()));
  } catch (e) {
    error.value =
      e instanceof ApiError && e.response.status === 404
        ? 'This invitation link is invalid.'
        : 'Could not load this invitation.';
  } finally {
    loading.value = false;
  }
}

async function accept() {
  if (!appStore.isAuthenticated) {
    router.push({ name: 'login', query: { next: route.fullPath } });
    return;
  }
  submitting.value = true;
  try {
    await unwrap(api.POST('/api/invite-by-key/{key}/accept/', inviteKeyParams()));
    await appStore.fetchContext();
    result.value = 'accepted';
  } catch (e) {
    error.value = parseErrors(e).detail?.[0] || 'Failed to accept the invitation.';
  } finally {
    submitting.value = false;
  }
}

async function decline() {
  submitting.value = true;
  try {
    await unwrap(api.POST('/api/invite-by-key/{key}/decline/', inviteKeyParams()));
    result.value = 'declined';
  } catch (e) {
    error.value = parseErrors(e).detail?.[0] || 'Failed to decline the invitation.';
  } finally {
    submitting.value = false;
  }
}

function goToSignup() {
  router.push({ name: 'signup', query: { next: route.fullPath } });
}

function goToLogin() {
  router.push({ name: 'login', query: { next: route.fullPath } });
}

onMounted(loadInvite);
</script>

<template>
  <AuthLayout>
    <div v-if="loading" class="text-center text-sm text-gray-400">Loading invitation...</div>

    <div v-else-if="error || !invite" class="text-center">
      <h1 class="text-xl font-semibold text-gray-900 dark:text-white">Invitation Unavailable</h1>
      <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
        {{ error }}
      </p>
    </div>

    <div v-else-if="result === 'accepted'" class="text-center">
      <h1 class="text-xl font-semibold text-gray-900 dark:text-white">You've Joined {{ invite.organization_name }}!</h1>
      <RouterLink
        class="mt-4 inline-block rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        :to="{ name: 'home' }"
      >
        Continue
      </RouterLink>
    </div>

    <div v-else-if="result === 'declined'" class="text-center">
      <h1 class="text-xl font-semibold text-gray-900 dark:text-white">Invitation Declined</h1>
      <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">You can close this page.</p>
    </div>

    <div v-else-if="invite.is_expired" class="text-center">
      <h1 class="text-xl font-semibold text-gray-900 dark:text-white">Invitation Expired</h1>
      <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
        Ask {{ invite.sender_name }} to send you a new invitation.
      </p>
    </div>

    <div v-else-if="invite.is_already_member" class="text-center">
      <h1 class="text-xl font-semibold text-gray-900 dark:text-white">Already a Member</h1>
      <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">
        You're already a member of {{ invite.organization_name }}{{ sentencePeriod(invite.organization_name) }}
      </p>
      <RouterLink
        class="mt-4 inline-block rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        :to="{ name: 'home' }"
      >
        Continue
      </RouterLink>
    </div>

    <div v-else>
      <h1 class="text-center text-2xl font-semibold tracking-tight text-gray-900 dark:text-white">You're Invited!</h1>
      <p class="mt-2 text-center text-sm text-gray-500 dark:text-gray-400">
        <strong>{{ invite.sender_name }}</strong> invited you to join <strong>{{ invite.organization_name }}</strong
        >{{ sentencePeriod(invite.organization_name) }}
      </p>

      <div v-if="appStore.isAuthenticated" class="mt-6 space-y-2">
        <button
          type="button"
          class="w-full cursor-pointer rounded-md bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          :disabled="submitting"
          @click="accept"
        >
          Accept Invitation
        </button>
        <button
          type="button"
          class="w-full cursor-pointer rounded-md border border-gray-300 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700 disabled:opacity-50"
          :disabled="submitting"
          @click="decline"
        >
          Decline
        </button>
      </div>

      <div v-else class="mt-6 space-y-2">
        <p v-if="!appStore.signupOpen" class="pb-2 text-center text-sm text-gray-500 dark:text-gray-400">
          Sign up is currently closed. If you already have an account, sign in to join.
        </p>
        <button
          v-if="appStore.signupOpen"
          type="button"
          class="w-full cursor-pointer rounded-md bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
          @click="goToSignup"
        >
          Create an Account to Join
        </button>
        <button
          type="button"
          class="w-full cursor-pointer rounded-md border border-gray-300 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
          @click="goToLogin"
        >
          I Already Have an Account
        </button>
      </div>
    </div>
  </AuthLayout>
</template>
