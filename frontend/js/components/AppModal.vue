<script setup lang="ts">
import {
  DialogRoot,
  DialogPortal,
  DialogOverlay,
  DialogContent,
  DialogTitle,
  DialogDescription,
  DialogClose,
  VisuallyHidden,
} from 'reka-ui';
import { ref } from 'vue';

const props = withDefaults(defineProps<{ open?: boolean; title?: string; size?: '' | 'lg' | 'xl' }>(), {
  open: false,
  title: '',
  size: '',
});

const emit = defineEmits<{ close: []; openAutoFocus: [event: Event] }>();

function onOpenChange(val: boolean) {
  if (!val) emit('close');
}

// Fields a person types in. A checkbox, a radio or a file chooser isn't one, so a modal with only those keeps the
// default: focus on its close button.
const TEXT_FIELDS = ['text', 'email', 'password', 'search', 'tel', 'url', 'number']
  .map((type) => `input[type="${type}"]`)
  .concat(['input:not([type])', 'textarea'])
  .join(', ');

const body = ref<HTMLElement | null>(null);

function onOpenAutoFocus(event: Event) {
  emit('openAutoFocus', event);
  if (event.defaultPrevented) return;
  // A modal with a form starts in its first field, with what's there selected, the way the browser's prompt() did.
  const field = [...(body.value?.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(TEXT_FIELDS) ?? [])].find(
    (el) => !el.disabled && !el.readOnly,
  );
  if (!field) return;
  event.preventDefault();
  field.focus();
  field.select();
}
</script>

<template>
  <DialogRoot :open="props.open" @update:open="onOpenChange">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-black/50" />
      <DialogContent
        :class="[
          'fixed left-1/2 top-1/2 z-50 -translate-x-1/2 -translate-y-1/2',
          'w-full rounded-lg bg-white dark:bg-gray-800 shadow-xl',
          'max-h-[85vh] flex flex-col',
          size === 'xl' ? 'max-w-4xl' : size === 'lg' ? 'max-w-2xl' : 'max-w-md',
        ]"
        @open-auto-focus="onOpenAutoFocus"
      >
        <div class="flex items-center justify-between border-b border-gray-200 dark:border-gray-700 px-6 py-4">
          <DialogTitle class="text-lg font-semibold text-gray-900 dark:text-white">
            {{ title }}
          </DialogTitle>
          <VisuallyHidden as-child>
            <DialogDescription />
          </VisuallyHidden>
          <DialogClose
            aria-label="Close"
            class="cursor-pointer text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <svg class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path
                d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z"
              />
            </svg>
          </DialogClose>
        </div>
        <div ref="body" class="px-6 py-4 min-h-0 overflow-y-auto">
          <slot />
        </div>
        <div
          v-if="$slots.footer"
          class="flex justify-end gap-2 border-t border-gray-200 dark:border-gray-700 px-6 py-4"
        >
          <slot name="footer" />
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
