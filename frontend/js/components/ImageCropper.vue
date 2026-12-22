<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue';
import {
  MAX_ZOOM,
  MIN_ZOOM,
  computeCropLayout,
  createInitialCropState,
  getCropCoordinates,
  isDefaultCropState,
  panCrop,
  zoomCrop,
  type CropCoordinates,
  type CropState,
  type ImageDimensions,
  type Point,
  type ViewportDimensions,
} from '@/utils/imageCrop';

const DEFAULT_VIEWPORT: ViewportDimensions = { width: 480, height: 320 };
const ZOOM_STEP = 0.25;
const KEYBOARD_PAN_STEP = 10;
const KEYBOARD_PAN_SHIFT_STEP = 30;

const props = withDefaults(
  defineProps<{
    src: string;
    minZoom?: number;
    maxZoom?: number;
  }>(),
  {
    minZoom: MIN_ZOOM,
    maxZoom: MAX_ZOOM,
  },
);

const emit = defineEmits<{
  ready: [dimensions: ImageDimensions];
  change: [coordinates: CropCoordinates];
  error: [];
}>();

const zoomInputId = useId();
const viewportRef = ref<HTMLDivElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);
const imgRef = ref<HTMLImageElement | null>(null);

const cropState = ref<CropState | null>(null);
const isReady = ref(false);
const isDragging = ref(false);
const viewport = ref<ViewportDimensions>({ ...DEFAULT_VIEWPORT });

const activePointers = new Map<number, Point>();
let lastPinchDistance: number | null = null;
let resizeObserver: ResizeObserver | null = null;

const zoom = computed(() => cropState.value?.zoom ?? props.minZoom);
const zoomLabel = computed(() => `${zoom.value.toFixed(1)}×`);
const isAtDefault = computed(() => (cropState.value ? isDefaultCropState(cropState.value) : true));

function measureViewport(): ViewportDimensions {
  const el = viewportRef.value;
  if (el && el.clientWidth > 0 && el.clientHeight > 0) {
    return { width: el.clientWidth, height: el.clientHeight };
  }
  return viewport.value;
}

function updateState(next: CropState) {
  cropState.value = next;
  draw();
  emit('change', getCropCoordinates(next));
}

function onImageLoad() {
  const img = imgRef.value;
  if (!img || img.naturalWidth <= 0 || img.naturalHeight <= 0) return;
  viewport.value = measureViewport();
  isReady.value = true;
  const initial = createInitialCropState(img.naturalWidth, img.naturalHeight);
  cropState.value = initial;
  draw();
  emit('ready', { width: img.naturalWidth, height: img.naturalHeight });
  emit('change', getCropCoordinates(initial));
}

function onImageError() {
  isReady.value = false;
  cropState.value = null;
  draw();
  emit('error');
}

function draw() {
  const canvas = canvasRef.value;
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const vp = viewport.value;
  const dpr = window.devicePixelRatio || 1;
  const targetWidth = Math.max(1, Math.round(vp.width * dpr));
  const targetHeight = Math.max(1, Math.round(vp.height * dpr));
  if (canvas.width !== targetWidth || canvas.height !== targetHeight) {
    canvas.width = targetWidth;
    canvas.height = targetHeight;
  }

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = '#111827';
  ctx.fillRect(0, 0, vp.width, vp.height);

  const state = cropState.value;
  const img = imgRef.value;
  if (!state || !img || !isReady.value) return;

  const layout = computeCropLayout(state, vp);

  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, layout.imageX, layout.imageY, layout.imageWidth, layout.imageHeight);

  // Darken everything outside the 1:1 crop square.
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, vp.width, vp.height);
  ctx.rect(layout.cropLeft, layout.cropTop, layout.cropSize, layout.cropSize);
  ctx.fillStyle = 'rgba(0, 0, 0, 0.6)';
  ctx.fill('evenodd');
  ctx.restore();

  // Gently dim the square corners outside the circular avatar preview guide.
  const centerX = layout.cropLeft + layout.cropSize / 2;
  const centerY = layout.cropTop + layout.cropSize / 2;
  const radius = layout.cropSize / 2;
  ctx.save();
  ctx.beginPath();
  ctx.rect(layout.cropLeft, layout.cropTop, layout.cropSize, layout.cropSize);
  ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(0, 0, 0, 0.28)';
  ctx.fill('evenodd');
  ctx.restore();

  // Rule-of-thirds alignment grid while dragging.
  if (isDragging.value) {
    ctx.save();
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)';
    ctx.lineWidth = 1;
    for (let i = 1; i <= 2; i += 1) {
      const x = layout.cropLeft + (layout.cropSize * i) / 3;
      const y = layout.cropTop + (layout.cropSize * i) / 3;
      ctx.beginPath();
      ctx.moveTo(x, layout.cropTop);
      ctx.lineTo(x, layout.cropTop + layout.cropSize);
      ctx.moveTo(layout.cropLeft, y);
      ctx.lineTo(layout.cropLeft + layout.cropSize, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  // Subtle square crop boundary.
  ctx.save();
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)';
  ctx.lineWidth = 1;
  ctx.strokeRect(layout.cropLeft + 0.5, layout.cropTop + 0.5, layout.cropSize - 1, layout.cropSize - 1);
  ctx.restore();

  // Crisp circular avatar framing guide.
  ctx.save();
  ctx.beginPath();
  ctx.arc(centerX, centerY, Math.max(0, radius - 0.75), 0, Math.PI * 2);
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.9)';
  ctx.lineWidth = 1.5;
  ctx.stroke();
  ctx.restore();
}

function getPinchMetrics(): { distance: number; midpoint: Point } | null {
  if (activePointers.size !== 2 || !canvasRef.value) return null;
  const [first, second] = [...activePointers.values()];
  const distance = Math.hypot(second.x - first.x, second.y - first.y);
  const rect = canvasRef.value.getBoundingClientRect();
  const midpoint = {
    x: (first.x + second.x) / 2 - rect.left,
    y: (first.y + second.y) / 2 - rect.top,
  };
  return { distance, midpoint };
}

function onPointerDown(event: PointerEvent) {
  if (!isReady.value || !cropState.value) return;
  if (event.pointerType === 'mouse' && event.button !== 0) return;

  canvasRef.value?.setPointerCapture?.(event.pointerId);
  activePointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  isDragging.value = true;

  if (activePointers.size === 2) {
    lastPinchDistance = getPinchMetrics()?.distance ?? null;
  }
  draw();
}

function onPointerMove(event: PointerEvent) {
  if (!activePointers.has(event.pointerId) || !cropState.value) return;

  const previous = activePointers.get(event.pointerId)!;
  const current = { x: event.clientX, y: event.clientY };
  activePointers.set(event.pointerId, current);

  if (activePointers.size === 1) {
    const deltaX = current.x - previous.x;
    const deltaY = current.y - previous.y;
    updateState(panCrop(cropState.value, deltaX, deltaY, measureViewport()));
  } else if (activePointers.size === 2) {
    const metrics = getPinchMetrics();
    if (metrics && lastPinchDistance && lastPinchDistance > 0 && metrics.distance > 0) {
      const factor = metrics.distance / lastPinchDistance;
      updateState(
        zoomCrop(cropState.value, cropState.value.zoom * factor, {
          viewport: measureViewport(),
          anchor: metrics.midpoint,
          minZoom: props.minZoom,
          maxZoom: props.maxZoom,
        }),
      );
    }
    lastPinchDistance = metrics?.distance ?? null;
  }
}

function onPointerUp(event: PointerEvent) {
  if (!activePointers.has(event.pointerId)) return;
  activePointers.delete(event.pointerId);
  if (activePointers.size < 2) {
    lastPinchDistance = null;
  }
  if (activePointers.size === 0) {
    isDragging.value = false;
    draw();
  }
}

function onWheel(event: WheelEvent) {
  if (!isReady.value || !cropState.value || !canvasRef.value) return;
  const rect = canvasRef.value.getBoundingClientRect();
  const anchor: Point = {
    x: event.clientX - rect.left,
    y: event.clientY - rect.top,
  };
  const clampedDelta = Math.max(-150, Math.min(150, event.deltaY));
  const factor = Math.exp(-clampedDelta * 0.0025);
  updateState(
    zoomCrop(cropState.value, cropState.value.zoom * factor, {
      viewport: measureViewport(),
      anchor,
      minZoom: props.minZoom,
      maxZoom: props.maxZoom,
    }),
  );
}

function setZoom(targetZoom: number) {
  if (!isReady.value || !cropState.value) return;
  updateState(
    zoomCrop(cropState.value, targetZoom, {
      minZoom: props.minZoom,
      maxZoom: props.maxZoom,
    }),
  );
}

function onZoomInput(event: Event) {
  const value = Number.parseFloat((event.target as HTMLInputElement).value);
  if (!Number.isNaN(value)) {
    setZoom(value);
  }
}

function stepZoom(delta: number) {
  setZoom(zoom.value + delta);
}

function reset() {
  if (!isReady.value || !cropState.value) return;
  updateState(createInitialCropState(cropState.value.naturalWidth, cropState.value.naturalHeight));
}

function onKeyDown(event: KeyboardEvent) {
  if (!isReady.value || !cropState.value) return;

  const step = event.shiftKey ? KEYBOARD_PAN_SHIFT_STEP : KEYBOARD_PAN_STEP;
  const vp = measureViewport();

  switch (event.key) {
    case 'ArrowLeft':
      event.preventDefault();
      updateState(panCrop(cropState.value, step, 0, vp));
      break;
    case 'ArrowRight':
      event.preventDefault();
      updateState(panCrop(cropState.value, -step, 0, vp));
      break;
    case 'ArrowUp':
      event.preventDefault();
      updateState(panCrop(cropState.value, 0, step, vp));
      break;
    case 'ArrowDown':
      event.preventDefault();
      updateState(panCrop(cropState.value, 0, -step, vp));
      break;
    case '+':
    case '=':
      event.preventDefault();
      stepZoom(ZOOM_STEP);
      break;
    case '-':
    case '_':
      event.preventDefault();
      stepZoom(-ZOOM_STEP);
      break;
    case '0':
      event.preventDefault();
      reset();
      break;
  }
}

function getResult(): { coordinates: CropCoordinates } | null {
  if (!isReady.value || !cropState.value) return null;
  return { coordinates: getCropCoordinates(cropState.value) };
}

watch(
  () => props.src,
  () => {
    isReady.value = false;
    cropState.value = null;
    activePointers.clear();
    lastPinchDistance = null;
    isDragging.value = false;
    draw();
  },
);

onMounted(() => {
  viewport.value = measureViewport();
  if (typeof ResizeObserver !== 'undefined' && viewportRef.value) {
    resizeObserver = new ResizeObserver(() => {
      const next = measureViewport();
      if (next.width !== viewport.value.width || next.height !== viewport.value.height) {
        viewport.value = next;
        draw();
      }
    });
    resizeObserver.observe(viewportRef.value);
  }
  if (imgRef.value?.complete && imgRef.value.naturalWidth > 0) {
    onImageLoad();
  }
});

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  resizeObserver = null;
});

defineExpose({ getResult, reset });
</script>

<template>
  <div>
    <!-- Loaded via <img> so the browser decodes data: URLs through CSP img-src and reports natural dimensions. -->
    <img
      ref="imgRef"
      :src="props.src"
      alt=""
      aria-hidden="true"
      class="sr-only"
      @load="onImageLoad"
      @error="onImageError"
    />

    <div ref="viewportRef" class="relative h-80 w-full overflow-hidden rounded-lg bg-gray-900 select-none touch-none">
      <canvas
        ref="canvasRef"
        tabindex="0"
        role="application"
        aria-label="Image crop area. Drag or use arrow keys to reposition, plus or minus to zoom, 0 to reset."
        :class="[
          'block h-full w-full focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-blue-500',
          isDragging ? 'cursor-grabbing' : 'cursor-grab',
        ]"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerUp"
        @wheel.prevent="onWheel"
        @keydown="onKeyDown"
      />
    </div>

    <div class="mt-3 flex items-center gap-2.5">
      <label :for="zoomInputId" class="text-xs font-medium text-gray-600 dark:text-gray-400">Zoom</label>
      <button
        type="button"
        aria-label="Zoom out"
        class="cursor-pointer rounded-md border border-gray-300 p-1 text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        :disabled="!isReady || zoom <= props.minZoom"
        @click="stepZoom(-ZOOM_STEP)"
      >
        <svg class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
          <path
            fill-rule="evenodd"
            d="M4 10a.75.75 0 01.75-.75h10.5a.75.75 0 010 1.5H4.75A.75.75 0 014 10z"
            clip-rule="evenodd"
          />
        </svg>
      </button>
      <input
        :id="zoomInputId"
        type="range"
        :min="props.minZoom"
        :max="props.maxZoom"
        step="0.01"
        :value="zoom"
        :disabled="!isReady"
        class="h-1.5 flex-1 cursor-pointer accent-blue-600 disabled:cursor-not-allowed disabled:opacity-40"
        @input="onZoomInput"
      />
      <button
        type="button"
        aria-label="Zoom in"
        class="cursor-pointer rounded-md border border-gray-300 p-1 text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        :disabled="!isReady || zoom >= props.maxZoom"
        @click="stepZoom(ZOOM_STEP)"
      >
        <svg class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
          <path
            d="M10.75 4.75a.75.75 0 00-1.5 0v4.5h-4.5a.75.75 0 000 1.5h4.5v4.5a.75.75 0 001.5 0v-4.5h4.5a.75.75 0 000-1.5h-4.5v-4.5z"
          />
        </svg>
      </button>
      <span class="w-10 text-right text-xs tabular-nums text-gray-600 dark:text-gray-400">
        {{ zoomLabel }}
      </span>
      <button
        type="button"
        class="cursor-pointer rounded-md border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        :disabled="!isReady || isAtDefault"
        @click="reset"
      >
        Reset
      </button>
    </div>

    <p class="mt-1.5 text-xs text-gray-500 dark:text-gray-400">Drag to reposition. Scroll or use the slider to zoom.</p>
  </div>
</template>
