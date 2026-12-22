<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { Monitor, Moon, Sun, SwatchBook } from 'lucide-vue-next';

const currentTheme = ref('auto');

function setTheme(theme: string) {
  currentTheme.value = theme;
  localStorage.setItem('theme', theme);
  if (theme === 'auto') {
    const resolved = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', resolved);
  } else {
    document.documentElement.setAttribute('data-theme', theme);
  }
}

onMounted(() => {
  currentTheme.value = localStorage.getItem('theme') || 'auto';
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    if (currentTheme.value === 'auto') {
      setTheme('auto');
    }
  });
});
</script>

<template>
  <div class="flex items-center justify-between px-4 py-2">
    <span class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
      <SwatchBook class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
      Theme
    </span>
    <div class="inline-flex rounded-full border border-gray-200 dark:border-gray-600">
      <button
        type="button"
        class="cursor-pointer rounded-l-full p-1.5 text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
        :class="{ 'bg-gray-200 dark:bg-gray-600': currentTheme === 'light' }"
        aria-label="Light Theme"
        :aria-pressed="currentTheme === 'light'"
        @click="setTheme('light')"
      >
        <Sun class="h-4 w-4" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="cursor-pointer border-x border-gray-200 p-1.5 text-gray-700 hover:bg-gray-100 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        :class="{ 'bg-gray-200 dark:bg-gray-600': currentTheme === 'dark' }"
        aria-label="Dark Theme"
        :aria-pressed="currentTheme === 'dark'"
        @click="setTheme('dark')"
      >
        <Moon class="h-4 w-4" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="cursor-pointer rounded-r-full p-1.5 text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
        :class="{ 'bg-gray-200 dark:bg-gray-600': currentTheme === 'auto' }"
        aria-label="Auto Theme"
        :aria-pressed="currentTheme === 'auto'"
        @click="setTheme('auto')"
      >
        <Monitor class="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
