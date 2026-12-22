<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { Upload } from '@lucide/vue';
import AppModal from './AppModal.vue';
import ImageCropper from './ImageCropper.vue';
import UserAvatar from './UserAvatar.vue';
import { useAppStore } from '@/stores/app';
import { api, formDataBody, parseErrors, unwrap } from '@/utils/api';

const props = withDefaults(defineProps<{ currentAvatarUrl?: string; userName?: string }>(), {
  currentAvatarUrl: '',
  userName: '',
});

const appStore = useAppStore();

const avatarUrl = ref(props.currentAvatarUrl);
const showModal = ref(false);
const imageFile = ref<File | null>(null);
const imageSrc = ref<string | null>(null);
const cropperRef = ref<InstanceType<typeof ImageCropper> | null>(null);
const cropReady = ref(false);
const loading = ref(false);
const error = ref('');
let activeReader: FileReader | null = null;

watch(
  () => props.currentAvatarUrl,
  (url) => {
    avatarUrl.value = url;
  },
);

const hasAvatar = computed(() => Boolean(avatarUrl.value));

function onFileSelect(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;

  const allowed = ['image/jpeg', 'image/png', 'image/webp'];
  if (!allowed.includes(file.type)) {
    error.value = 'Please select a JPEG, PNG, or WebP image.';
    input.value = '';
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    error.value = 'Image must be under 10 MB.';
    input.value = '';
    return;
  }

  error.value = '';
  cropReady.value = false;
  imageFile.value = file;
  // Cancel an earlier read in case the user picked a file in rapid succession;
  // otherwise the older onload could fire after the newer one and clobber
  // imageSrc with the previous selection.
  if (activeReader) activeReader.abort();
  const reader = new FileReader();
  activeReader = reader;

  reader.onload = () => {
    if (activeReader === reader) {
      imageSrc.value = typeof reader.result === 'string' ? reader.result : null;
      activeReader = null;
    }
  };
  reader.readAsDataURL(file);
}

function onCropperReady() {
  cropReady.value = true;
}

function onCropperError() {
  cropReady.value = false;
  error.value = 'Could not load the selected image.';
}

function openModal() {
  imageSrc.value = null;
  imageFile.value = null;
  cropReady.value = false;
  error.value = '';
  showModal.value = true;
}

function closeModal() {
  if (activeReader) {
    activeReader.abort();
    activeReader = null;
  }
  showModal.value = false;
  imageSrc.value = null;
  imageFile.value = null;
  cropReady.value = false;
  error.value = '';
}

async function save() {
  const result = cropperRef.value?.getResult();
  if (!imageFile.value || !result) return;

  loading.value = true;
  error.value = '';

  try {
    const data = await unwrap(
      api.POST('/api/avatar/', {
        body: { image: imageFile.value, crop_data: JSON.stringify(result.coordinates) },
        bodySerializer: formDataBody,
      }),
    );

    avatarUrl.value = data.avatar_url ?? '';
    if (appStore.user) {
      appStore.setUser({ ...appStore.user, avatar_url: data.avatar_url });
    }
    closeModal();
  } catch (err) {
    error.value = parseErrors(err).image?.[0] || 'Upload failed. Please try again.';
  } finally {
    loading.value = false;
  }
}

async function removeAvatar() {
  loading.value = true;
  error.value = '';

  try {
    await unwrap(api.DELETE('/api/avatar/'));
    avatarUrl.value = '';
    if (appStore.user) {
      appStore.setUser({ ...appStore.user, avatar_url: null });
    }
  } catch {
    error.value = 'Failed to remove avatar.';
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="flex items-center gap-4">
    <img v-if="hasAvatar" :src="avatarUrl" alt="Profile photo" class="h-16 w-16 rounded-full object-cover" />
    <UserAvatar v-else :name="userName" size="rail" class="!h-16 !w-16 !text-base" />
    <div class="flex gap-2">
      <button
        type="button"
        class="cursor-pointer rounded-md border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        @click="openModal"
      >
        Change Photo
      </button>
      <button
        v-if="hasAvatar"
        type="button"
        class="cursor-pointer rounded-md border border-red-300 px-3 py-1.5 text-sm font-medium text-red-600 hover:bg-red-50 dark:border-red-700 dark:text-red-400 dark:hover:bg-red-900/20"
        :disabled="loading"
        @click="removeAvatar"
      >
        Remove
      </button>
    </div>
  </div>

  <AppModal :open="showModal" title="Change Profile Photo" size="lg" @close="closeModal">
    <div v-if="!imageSrc" class="text-center py-8">
      <!-- The file input is visually hidden, not display: none, so Tab reaches it; the label shows its focus ring. -->
      <label
        class="cursor-pointer inline-flex items-center gap-2 rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-blue-600"
      >
        <Upload class="h-5 w-5" aria-hidden="true" />
        Choose an Image
        <input type="file" accept="image/jpeg,image/png,image/webp" class="sr-only" @change="onFileSelect" />
      </label>
      <p class="mt-2 text-sm text-gray-500 dark:text-gray-400">JPEG, PNG, or WebP up to 10 MB</p>
    </div>

    <div v-else>
      <ImageCropper
        ref="cropperRef"
        :src="imageSrc"
        data-testid="avatar-cropper"
        @ready="onCropperReady"
        @error="onCropperError"
      />
    </div>

    <p v-if="error" class="mt-2 text-sm text-red-600">
      {{ error }}
    </p>

    <template v-if="imageSrc" #footer>
      <button
        type="button"
        class="cursor-pointer rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        @click="closeModal"
      >
        Cancel
      </button>
      <button
        type="button"
        class="cursor-pointer rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        :disabled="loading || !cropReady"
        @click="save"
      >
        {{ loading ? 'Saving...' : 'Save' }}
      </button>
    </template>
  </AppModal>
</template>
