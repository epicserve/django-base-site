<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { CircleCheck, CircleX, Info, X } from 'lucide-vue-next';
import { ToastAction, ToastClose, ToastProvider, ToastRoot, ToastTitle, ToastViewport } from 'reka-ui';
import {
  setToastRef,
  type ToastAction as ToastActionOptions,
  type ToastOptions,
  type ToastType,
} from '../composables/useToast';

interface Toast {
  id: number;
  message: string;
  type: ToastType;
  duration: number;
  action?: ToastActionOptions;
  open: boolean;
}

const toasts = ref<Toast[]>([]);
let nextId = 0;

function addToast(message: string, type: ToastType = 'success', { duration = 4000, action }: ToastOptions = {}) {
  const id = nextId;
  nextId += 1;
  toasts.value.push({
    id,
    message,
    type,
    duration,
    action,
    open: true,
  });
}

function removeToast(id: number) {
  toasts.value = toasts.value.filter((t) => t.id !== id);
}

onMounted(() => setToastRef({ addToast }));
onUnmounted(() => setToastRef(null));
</script>

<template>
  <ToastProvider :duration="4000" swipe-direction="right">
    <ToastRoot
      v-for="toast in toasts"
      :key="toast.id"
      v-model:open="toast.open"
      :duration="toast.duration"
      class="toast-root group pointer-events-auto flex items-start gap-3 rounded-lg border bg-white px-4 py-3 text-sm shadow-lg ring-1 ring-black/5 dark:bg-gray-800 dark:ring-white/10"
      :class="toast.type === 'error' ? 'border-red-200 dark:border-red-900/50' : 'border-gray-200 dark:border-gray-700'"
      @animationend="
        (e: AnimationEvent) => {
          if (!toast.open && e.animationName.includes('slide-out')) removeToast(toast.id);
        }
      "
    >
      <CircleX v-if="toast.type === 'error'" class="mt-0.5 h-5 w-5 shrink-0 text-red-500" aria-hidden="true" />
      <Info
        v-else-if="toast.type === 'info'"
        class="mt-0.5 h-5 w-5 shrink-0 text-indigo-500 dark:text-indigo-400"
        aria-hidden="true"
      />
      <CircleCheck v-else class="mt-0.5 h-5 w-5 shrink-0 text-green-500" aria-hidden="true" />
      <ToastTitle class="flex-1 pt-0.5 font-medium text-gray-900 dark:text-gray-100">
        {{ toast.message }}
      </ToastTitle>
      <ToastAction v-if="toast.action" :alt-text="toast.action.altText" as-child>
        <button
          type="button"
          class="-my-0.5 shrink-0 cursor-pointer rounded-md bg-indigo-600 px-3 py-1 font-medium text-white hover:bg-indigo-500 dark:bg-indigo-500 dark:hover:bg-indigo-400"
          @click="toast.action.onClick()"
        >
          {{ toast.action.label }}
        </button>
      </ToastAction>
      <ToastClose as-child>
        <button
          type="button"
          aria-label="Close"
          class="cursor-pointer shrink-0 rounded p-0.5 text-gray-400 transition hover:text-gray-600 focus-visible:opacity-100 group-hover:opacity-100 dark:hover:text-gray-200"
          :class="Number.isFinite(toast.duration) ? 'opacity-0 [@media(hover:none)]:opacity-100' : 'opacity-100'"
        >
          <X class="h-4 w-4" aria-hidden="true" />
        </button>
      </ToastClose>
    </ToastRoot>

    <ToastViewport class="fixed bottom-4 right-4 z-50 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2 outline-none" />
  </ToastProvider>
</template>

<style>
@keyframes toast-slide-in {
  from {
    transform: translateY(100%) scale(0.9);
    opacity: 0;
  }
  to {
    transform: translateY(0) scale(1);
    opacity: 1;
  }
}

@keyframes toast-slide-out {
  from {
    transform: translateY(0) scale(1);
    opacity: 1;
  }
  to {
    transform: translateY(100%) scale(0.9);
    opacity: 0;
  }
}

@keyframes toast-swipe-out {
  from {
    transform: translateX(var(--reka-toast-swipe-end-x));
  }
  to {
    transform: translateX(calc(100% + 1rem));
  }
}

.toast-root {
  transition: transform 200ms ease-out;
}

.toast-root[data-state='open'] {
  animation: toast-slide-in 400ms cubic-bezier(0.21, 1.02, 0.73, 1);
}

.toast-root[data-state='closed'] {
  animation: toast-slide-out 200ms cubic-bezier(0.06, 0.71, 0.55, 1);
}

.toast-root[data-swipe='move'] {
  transform: translateX(var(--reka-toast-swipe-move-x));
  transition: none;
}

.toast-root[data-swipe='cancel'] {
  transform: translateX(0);
}

.toast-root[data-swipe='end'] {
  animation: toast-swipe-out 150ms ease-out;
}
</style>
