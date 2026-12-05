<script setup lang="ts">
import { computed } from 'vue';
import { RouterView, useRoute } from 'vue-router';
import AppLayout from '@/layouts/AppLayout.vue';
import { useAppStore } from '@/stores/app';
import { pageMounted } from '@/utils/scrollBehavior';

const appStore = useAppStore();
const route = useRoute();

// Routes with `meta.publicChrome` (e.g. /pricing) draw their own header
// and should not be wrapped in AppLayout even when the user is authenticated.
const useAppLayout = computed(() => appStore.isAuthenticated && !route.meta?.publicChrome);

function reloadForUpdate() {
  window.location.reload();
}

// `<html data-page>` names the path of the page on screen once it has mounted, so an e2e test can wait for a page
// without knowing what's on it (e2e/test_content_security_policy.py).
function onPageMounted(path: string) {
  pageMounted(path);
  document.documentElement.dataset.page = path;
}
</script>

<template>
  <div v-if="appStore.loading" class="flex min-h-screen items-center justify-center bg-white dark:bg-gray-900">
    <div class="text-gray-400 dark:text-gray-500">Loading...</div>
  </div>
  <template v-else>
    <div
      v-if="appStore.updateAvailable"
      class="fixed inset-x-0 top-0 z-50 flex items-center justify-center gap-3 bg-indigo-600 px-4 py-2 text-sm text-white shadow"
    >
      <span>A new version of the app is available.</span>
      <button
        class="cursor-pointer rounded bg-white/15 px-3 py-1 font-medium hover:bg-white/25"
        @click="reloadForUpdate"
      >
        Reload
      </button>
    </div>
    <AppLayout v-if="useAppLayout">
      <RouterView v-slot="{ Component, route: r }">
        <Transition name="page" mode="out-in">
          <component :is="Component" :key="r.path" @vue:mounted="onPageMounted(r.path)" />
        </Transition>
      </RouterView>
    </AppLayout>
    <RouterView v-else v-slot="{ Component, route: r }">
      <Transition name="page" mode="out-in">
        <component :is="Component" :key="r.path" @vue:mounted="onPageMounted(r.path)" />
      </Transition>
    </RouterView>
  </template>
</template>

<style scoped>
.page-enter-active,
.page-leave-active {
  transition:
    opacity 0.15s ease,
    transform 0.15s ease;
}
.page-enter-from {
  opacity: 0;
  transform: translateY(4px);
}
.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
