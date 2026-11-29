<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import DeleteOrganizationModal from '@/components/DeleteOrganizationModal.vue';
import { showToast } from '@/composables/useToast';
import { useAppStore } from '@/stores/app';
import { hasLiveSubscription } from '@/utils/billing';

const appStore = useAppStore();
const router = useRouter();
const deleteOpen = ref(false);
const hasSubscription = computed(() => hasLiveSubscription(appStore.billing));

async function onDeleted() {
  deleteOpen.value = false;
  await appStore.fetchContext();
  showToast('Organization deleted.');
  await router.push('/');
}
</script>

<template>
  <div class="space-y-8">
    <div
      class="rounded-lg border border-dashed border-gray-300 bg-gray-50 px-4 py-6 text-sm text-gray-500 dark:border-gray-700 dark:bg-gray-900/30 dark:text-gray-400"
    >
      <p class="font-medium text-gray-700 dark:text-gray-200">General Organization Settings</p>
      <p class="mt-1">
        Add your organization-level settings fields here &mdash; for example display name, slug, default locale, billing
        email, or anything else specific to your project.
      </p>
    </div>

    <section
      v-if="appStore.org && appStore.can('delete_organization')"
      class="rounded-lg border border-red-300 p-4 dark:border-red-900"
    >
      <h2 class="text-base font-semibold text-red-700 dark:text-red-400">Danger Zone</h2>
      <div class="mt-2 flex flex-wrap items-center justify-between gap-4">
        <p class="text-sm text-gray-600 dark:text-gray-300">
          Deleting {{ appStore.org.name }} permanently deletes all of its data and removes every member. This can't be
          undone.
        </p>
        <button
          type="button"
          class="cursor-pointer rounded-md bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
          @click="deleteOpen = true"
        >
          Delete Organization
        </button>
      </div>
      <DeleteOrganizationModal
        :open="deleteOpen"
        :org-name="appStore.org.name"
        :org-slug="appStore.org.slug"
        :has-subscription="hasSubscription"
        @close="deleteOpen = false"
        @deleted="onDeleted"
      />
    </section>
  </div>
</template>
