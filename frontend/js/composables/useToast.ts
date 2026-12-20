import { ref } from 'vue';

export type ToastType = 'success' | 'error' | 'info';

/** A button in the toast. `altText` tells screen reader users how to do the same without the toast. */
export interface ToastAction {
  label: string;
  altText: string;
  onClick: () => void;
}

export interface ToastOptions {
  /** How long the toast stays, in milliseconds (4000 by default). `Infinity` keeps it until it's closed. */
  duration?: number;
  action?: ToastAction;
}

/** What `AppToast` registers with `setToastRef()` while it's mounted. */
export interface ToastHost {
  addToast(message: string, type?: ToastType, options?: ToastOptions): void;
}

const toastRef = ref<ToastHost | null>(null);

// Toasts shown before `AppToast` has mounted, such as one from App.vue's setup, wait here until it does.
let waiting: Parameters<ToastHost['addToast']>[] = [];

export function setToastRef(instance: ToastHost | null) {
  toastRef.value = instance;
  if (!instance) return;
  const toasts = waiting;
  waiting = [];
  for (const toast of toasts) instance.addToast(...toast);
}

export function clearWaitingToasts() {
  waiting = [];
}

export function showToast(message: string, type: ToastType = 'success', options: ToastOptions = {}) {
  if (toastRef.value) {
    toastRef.value.addToast(message, type, options);
  } else {
    waiting.push([message, type, options]);
  }
}
