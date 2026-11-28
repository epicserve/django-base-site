<script setup lang="ts">
import { nextTick, ref, watch } from 'vue';
import type { components } from '@/api/schema';
import { api, parseErrors, unwrap } from '@/utils/api';
import { startImpersonating } from '@/utils/hijack';
import UserAvatar from '@/components/UserAvatar.vue';

const query = ref('');
const results = ref<components['schemas']['ImpersonateUserOut'][]>([]);
const loading = ref(false);
const searchError = ref('');
const selectedIndex = ref(-1);
const rowRefs = ref<HTMLElement[]>([]);
let debounceTimer: ReturnType<typeof setTimeout> | undefined;

watch(query, (q) => {
  clearTimeout(debounceTimer);
  if (q.trim().length < 2) {
    results.value = [];
    selectedIndex.value = -1;
    searchError.value = '';
    return;
  }
  debounceTimer = setTimeout(async () => {
    loading.value = true;
    searchError.value = '';
    try {
      rowRefs.value = [];
      results.value = await unwrap(api.GET('/api/users/impersonate-search/', { params: { query: { q: q.trim() } } }));
      selectedIndex.value = results.value.length ? 0 : -1;
    } catch (err) {
      // An empty list would read as "No users found", so say the search itself failed.
      results.value = [];
      selectedIndex.value = -1;
      searchError.value = parseErrors(err).detail?.[0] || 'Failed to search users.';
    } finally {
      loading.value = false;
    }
  }, 250);
});

function setRowRef(el: unknown, index: number) {
  if (el instanceof HTMLElement) {
    rowRefs.value[index] = el;
  }
}

async function focusRow(index: number) {
  selectedIndex.value = index;
  await nextTick();
  rowRefs.value[index]?.focus();
}

function onSearchKeydown(e: KeyboardEvent) {
  if (!results.value.length) return;
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    focusRow(0);
  } else if (e.key === 'Enter' && selectedIndex.value >= 0) {
    e.preventDefault();
    startImpersonating(results.value[selectedIndex.value].id);
  }
}

function onRowKeydown(e: KeyboardEvent, index: number) {
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    if (index < results.value.length - 1) {
      focusRow(index + 1);
    }
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    if (index === 0) {
      selectedIndex.value = -1;
      document.getElementById('search')?.focus();
    } else {
      focusRow(index - 1);
    }
  } else if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault();
    startImpersonating(results.value[index].id);
  }
}
</script>

<template>
  <div class="mx-auto max-w-3xl">
    <div class="mb-6">
      <h1 class="text-2xl font-semibold text-gray-900 dark:text-white">Impersonate User</h1>
      <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">Search for the user you want to impersonate</p>
    </div>
    <div class="rounded-xl border border-gray-200 bg-white px-8 py-8 shadow-sm dark:border-gray-700 dark:bg-gray-800">
      <label class="sr-only" for="search">Search</label>
      <input
        id="search"
        v-model="query"
        type="search"
        class="w-full rounded-lg border border-gray-300 px-3 py-2.5 text-sm shadow-sm placeholder:text-gray-400 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 dark:border-gray-600 dark:bg-gray-700 dark:text-white"
        placeholder="Search by name, username, or email..."
        autofocus
        @keydown="onSearchKeydown"
      />
    </div>

    <div
      v-if="results.length"
      class="mt-6 rounded-xl border border-gray-200 bg-white shadow-sm dark:border-gray-700 dark:bg-gray-800"
    >
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead>
            <tr class="border-b border-gray-200 dark:border-gray-700">
              <th class="px-6 py-3 text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                Name
              </th>
              <th class="px-6 py-3 text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                Email
              </th>
              <th class="px-6 py-3 text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                Username
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100 dark:divide-gray-700">
            <tr
              v-for="(user, index) in results"
              :key="user.id"
              :ref="(el) => setRowRef(el, index)"
              tabindex="0"
              class="cursor-pointer transition hover:bg-gray-50 focus:bg-blue-50 focus:outline-none dark:hover:bg-gray-700/50 dark:focus:bg-blue-900/30"
              :class="{ 'bg-blue-50 dark:bg-blue-900/30': selectedIndex === index }"
              @click="startImpersonating(user.id)"
              @focus="selectedIndex = index"
              @keydown="onRowKeydown($event, index)"
            >
              <td class="px-6 py-3">
                <span class="inline-flex items-center gap-2 font-medium text-blue-600 dark:text-blue-400">
                  <UserAvatar :src="user.avatar_url || ''" :name="user.full_name || user.username || ''" size="md" />
                  {{ user.full_name || user.username }}
                </span>
              </td>
              <td class="px-6 py-3 text-gray-700 dark:text-gray-300">
                {{ user.email }}
              </td>
              <td class="px-6 py-3 text-gray-700 dark:text-gray-300">
                {{ user.username }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div
      v-else-if="searchError && !loading"
      role="alert"
      class="mt-6 rounded-xl border border-red-200 bg-red-50 px-8 py-10 text-center shadow-sm dark:border-red-800 dark:bg-red-900/30"
    >
      <p class="text-red-700 dark:text-red-300">{{ searchError }}</p>
    </div>
    <div
      v-else-if="query.trim().length >= 2 && !loading"
      class="mt-6 rounded-xl border border-gray-200 bg-white px-8 py-10 text-center shadow-sm dark:border-gray-700 dark:bg-gray-800"
    >
      <p class="text-gray-500 dark:text-gray-400">No users found matching "{{ query }}"</p>
    </div>
  </div>
</template>
