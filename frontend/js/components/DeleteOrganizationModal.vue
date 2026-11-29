<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import FormField from '@/accounts/components/FormField.vue';
import AppModal from '@/components/AppModal.vue';
import { api, parseErrors, unwrap } from '@/utils/api';

const props = defineProps<{
  open: boolean;
  orgName: string;
  orgSlug: string;
  // Whether the organization has a subscription that deleting it cancels.
  hasSubscription: boolean;
}>();

const emit = defineEmits<{ close: []; deleted: [] }>();

const confirmation = ref('');
const errors = ref<string[]>([]);
const submitting = ref(false);

// What the server expects too (`Organization.delete_confirmation_phrase`).
const phrase = computed(() => `delete ${props.orgSlug} and all its data`);
const matches = computed(() => confirmation.value.trim() === phrase.value);

watch(
  () => props.open,
  (open) => {
    if (open) {
      confirmation.value = '';
      errors.value = [];
    }
  },
);

async function submit() {
  if (!matches.value || submitting.value) return;
  submitting.value = true;
  errors.value = [];
  try {
    await unwrap(api.POST('/api/organization-settings/delete/', { body: { confirmation: confirmation.value } }));
    emit('deleted');
  } catch (err) {
    const parsed = parseErrors(err);
    errors.value = Object.values(parsed).flat();
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AppModal :open="open" title="Delete Organization" @close="emit('close')">
    <form id="delete-organization-form" class="space-y-4" @submit.prevent="submit">
      <p class="text-sm font-semibold text-red-700 dark:text-red-400">
        This can't be undone. There is no way to get {{ orgName }} back.
      </p>
      <ul class="list-disc space-y-1 pl-5 text-sm text-gray-700 dark:text-gray-300">
        <li>{{ orgName }} and all of its data, including its teams and invitations, will be permanently deleted.</li>
        <li>All other members will be removed and emailed that the organization was deleted.</li>
        <li v-if="hasSubscription">Its subscription will be canceled.</li>
      </ul>
      <FormField
        v-model="confirmation"
        :label="`Type “${phrase}” to Confirm`"
        :errors="errors"
        autocomplete="off"
        spellcheck="false"
      />
    </form>
    <template #footer>
      <button
        type="button"
        class="cursor-pointer px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 dark:bg-gray-700 dark:text-gray-300 dark:border-gray-600 dark:hover:bg-gray-600 dark:hover:text-white"
        @click="emit('close')"
      >
        Cancel
      </button>
      <button
        type="submit"
        form="delete-organization-form"
        :disabled="!matches || submitting"
        class="cursor-pointer px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-red-600"
      >
        {{ submitting ? 'Deleting...' : 'Delete This Organization' }}
      </button>
    </template>
  </AppModal>
</template>
