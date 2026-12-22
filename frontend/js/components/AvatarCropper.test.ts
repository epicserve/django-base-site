import { afterEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { nextTick } from 'vue';
import AvatarCropper from './AvatarCropper.vue';
import ImageCropper from './ImageCropper.vue';
import { initAppStore } from '@/stores/app';
import { api } from '@/utils/api';

vi.mock('@/utils/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/utils/api')>();
  return {
    ...actual,
    api: {
      ...actual.api,
      POST: vi.fn(),
      DELETE: vi.fn(),
    },
  };
});

function loadCropperImage(img: HTMLImageElement, naturalWidth: number, naturalHeight: number) {
  Object.defineProperty(img, 'naturalWidth', { value: naturalWidth, configurable: true });
  Object.defineProperty(img, 'naturalHeight', { value: naturalHeight, configurable: true });
  Object.defineProperty(img, 'complete', { value: true, configurable: true });
  img.dispatchEvent(new Event('load'));
}

describe('ImageCropper', () => {
  let wrapper: VueWrapper | undefined;

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
  });

  test('computes initial centered coordinates once loaded and supports zoom, drag, wheel, keyboard, and reset', async () => {
    wrapper = mount(ImageCropper, {
      props: { src: 'data:image/png;base64,abc' },
    });

    const vm = wrapper.vm as unknown as {
      getResult: () => { coordinates: { left: number; top: number; width: number; height: number } } | null;
      reset: () => void;
    };

    expect(vm.getResult()).toBeNull();

    const img = wrapper.get('img').element as HTMLImageElement;
    loadCropperImage(img, 800, 400);
    await nextTick();

    expect(wrapper.emitted('ready')?.[0]).toEqual([{ width: 800, height: 400 }]);
    expect(vm.getResult()?.coordinates).toEqual({ left: 200, top: 0, width: 400, height: 400 });

    // Zoom via range slider to 2x.
    const slider = wrapper.get('input[type="range"]');
    await slider.setValue('2');
    expect(vm.getResult()?.coordinates).toEqual({ left: 300, top: 100, width: 200, height: 200 });

    // Zoom in / out buttons adjust zoom.
    await wrapper.get('button[aria-label="Zoom in"]').trigger('click');
    expect(vm.getResult()?.coordinates.width).toBeLessThan(200);
    await wrapper.get('button[aria-label="Zoom out"]').trigger('click');
    expect(vm.getResult()?.coordinates).toEqual({ left: 300, top: 100, width: 200, height: 200 });

    // Drag to pan via pointer events.
    const canvas = wrapper.get('canvas');
    await canvas.trigger('pointerdown', { pointerId: 1, pointerType: 'mouse', button: 0, clientX: 200, clientY: 160 });
    await canvas.trigger('pointermove', { pointerId: 1, pointerType: 'mouse', clientX: 120, clientY: 120 });
    await canvas.trigger('pointerup', { pointerId: 1, pointerType: 'mouse', clientX: 120, clientY: 120 });
    const afterDrag = vm.getResult()!.coordinates;
    expect(afterDrag.left).toBeGreaterThan(300);
    expect(afterDrag.top).toBeGreaterThan(100);

    // Keyboard arrow keys pan, +/- zoom, and 0 resets.
    await canvas.trigger('keydown', { key: 'ArrowLeft' });
    expect(vm.getResult()!.coordinates.left).toBeLessThan(afterDrag.left);

    await canvas.trigger('keydown', { key: '+' });
    expect(vm.getResult()!.coordinates.width).toBeLessThan(200);

    // Wheel zoom out.
    const widthBeforeWheel = vm.getResult()!.coordinates.width;
    await canvas.trigger('wheel', { deltaY: 120, clientX: 240, clientY: 160 });
    expect(vm.getResult()!.coordinates.width).toBeGreaterThan(widthBeforeWheel);

    // Reset restores initial centered 1x crop.
    await canvas.trigger('keydown', { key: '0' });
    expect(vm.getResult()?.coordinates).toEqual({ left: 200, top: 0, width: 400, height: 400 });
  });

  test('emits error when the image fails to decode', async () => {
    wrapper = mount(ImageCropper, {
      props: { src: 'data:image/png;base64,corrupt' },
    });

    await wrapper.get('img').trigger('error');
    expect(wrapper.emitted('error')).toHaveLength(1);
  });
});

describe('AvatarCropper', () => {
  let wrapper: VueWrapper | undefined;

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
    document.body.innerHTML = '';
    vi.clearAllMocks();
    vi.unstubAllGlobals();
  });

  function mountCropper(props: { currentAvatarUrl?: string; userName?: string } = {}) {
    const store = initAppStore();
    store.setUser({
      id: 1,
      username: 'michael',
      email: 'michael@dundermifflin.com',
      first_name: 'Michael',
      last_name: 'Scott',
      timezone: 'America/Chicago',
      timezone_display: 'Central Time (US & Canada)',
      is_staff: false,
      is_superuser: false,
      is_hijacked: false,
      impersonation_banner_hidden: false,
      organizations: [],
      avatar_url: props.currentAvatarUrl || null,
    });
    wrapper = mount(AvatarCropper, {
      props: { userName: 'Michael Scott', ...props },
      attachTo: document.body,
    });
    return { wrapper, store };
  }

  async function selectFile(file: File) {
    const input = document.body.querySelector<HTMLInputElement>('input[type="file"]');
    if (!input) throw new Error('File input not found');
    Object.defineProperty(input, 'files', { value: [file], configurable: true });
    input.dispatchEvent(new Event('change'));
    await flushPromises();
    await nextTick();
  }

  test('validates file type and size before opening the cropper', async () => {
    mountCropper();

    const changeBtn = [...document.body.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Change Photo'),
    );
    changeBtn?.click();
    await nextTick();

    await selectFile(new File(['gif'], 'anim.gif', { type: 'image/gif' }));
    expect(document.body.textContent).toContain('Please select a JPEG, PNG, or WebP image.');
    expect(document.body.querySelector('[data-testid="avatar-cropper"]')).toBeNull();

    const oversized = new File(['x'], 'huge.png', { type: 'image/png' });
    Object.defineProperty(oversized, 'size', { value: 10 * 1024 * 1024 + 1 });
    await selectFile(oversized);
    expect(document.body.textContent).toContain('Image must be under 10 MB.');
    expect(document.body.querySelector('[data-testid="avatar-cropper"]')).toBeNull();
  });

  test('uploads the chosen image with crop_data and updates the app store', async () => {
    class MockFileReader {
      result: string | null = null;
      onload: (() => void) | null = null;
      abort() {}
      readAsDataURL() {
        this.result = 'data:image/png;base64,ZmFrZQ==';
        this.onload?.();
      }
    }
    vi.stubGlobal('FileReader', MockFileReader);

    vi.mocked(api.POST).mockResolvedValue({
      data: { avatar_url: '/public/media/avatars/thumbnails/michael.jpg' },
      response: new Response(null, { status: 200 }),
    } as never);

    const { store } = mountCropper();
    const changeBtn = [...document.body.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Change Photo'),
    );
    changeBtn?.click();
    await nextTick();

    const file = new File(['png-bytes'], 'michael.png', { type: 'image/png' });
    await selectFile(file);

    const cropperEl = document.body.querySelector('[data-testid="avatar-cropper"]');
    expect(cropperEl).not.toBeNull();

    const saveBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Save');
    expect(saveBtn?.disabled).toBe(true);

    const img = cropperEl?.querySelector('img') as HTMLImageElement;
    loadCropperImage(img, 600, 300);
    await nextTick();

    expect(saveBtn?.disabled).toBe(false);
    saveBtn?.click();
    await flushPromises();

    expect(api.POST).toHaveBeenCalledWith(
      '/api/avatar/',
      expect.objectContaining({
        body: {
          image: file,
          crop_data: JSON.stringify({ left: 150, top: 0, width: 300, height: 300 }),
        },
      }),
    );
    expect(store.user?.avatar_url).toBe('/public/media/avatars/thumbnails/michael.jpg');
    expect(document.body.querySelector('img[alt="Profile photo"]')?.getAttribute('src')).toBe(
      '/public/media/avatars/thumbnails/michael.jpg',
    );
  });

  test('removes the current avatar and clears the app store', async () => {
    vi.mocked(api.DELETE).mockResolvedValue({
      data: undefined,
      response: new Response(null, { status: 204 }),
    } as never);

    const { store } = mountCropper({ currentAvatarUrl: '/public/media/avatars/thumbnails/michael.jpg' });
    expect(document.body.querySelector('img[alt="Profile photo"]')).not.toBeNull();

    const removeBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Remove');
    removeBtn?.click();
    await flushPromises();

    expect(api.DELETE).toHaveBeenCalledWith('/api/avatar/');
    expect(store.user?.avatar_url).toBeNull();
    expect(document.body.querySelector('img[alt="Profile photo"]')).toBeNull();
  });
});
