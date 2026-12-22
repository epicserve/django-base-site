export const MIN_ZOOM = 1;
export const MAX_ZOOM = 4;
export const CROP_BOX_RATIO = 0.85;

export interface ImageDimensions {
  width: number;
  height: number;
}

export interface ViewportDimensions {
  width: number;
  height: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface CropState {
  naturalWidth: number;
  naturalHeight: number;
  /** Center X of the crop square in natural image pixels. */
  centerX: number;
  /** Center Y of the crop square in natural image pixels. */
  centerY: number;
  /** Zoom factor >= 1. At zoom = 1, the crop square spans min(naturalWidth, naturalHeight). */
  zoom: number;
}

export interface CropCoordinates {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface CropLayout {
  /** Side length of the centered 1:1 crop frame in viewport CSS pixels. */
  cropSize: number;
  cropLeft: number;
  cropTop: number;
  /** Viewport CSS pixels per natural image pixel. */
  scale: number;
  /** Drawn image rectangle in viewport CSS pixels. */
  imageX: number;
  imageY: number;
  imageWidth: number;
  imageHeight: number;
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function createInitialCropState(naturalWidth: number, naturalHeight: number): CropState {
  return {
    naturalWidth,
    naturalHeight,
    centerX: naturalWidth / 2,
    centerY: naturalHeight / 2,
    zoom: MIN_ZOOM,
  };
}

export function clampCropState(state: CropState, minZoom = MIN_ZOOM, maxZoom = MAX_ZOOM): CropState {
  if (state.naturalWidth <= 0 || state.naturalHeight <= 0) {
    return { ...state, zoom: clamp(state.zoom, minZoom, maxZoom) };
  }
  const zoom = clamp(state.zoom, minZoom, maxZoom);
  const minSide = Math.min(state.naturalWidth, state.naturalHeight);
  const half = minSide / zoom / 2;
  const centerX = clamp(state.centerX, half, state.naturalWidth - half);
  const centerY = clamp(state.centerY, half, state.naturalHeight - half);
  return {
    ...state,
    zoom,
    centerX,
    centerY,
  };
}

export function computeCropLayout(
  state: CropState,
  viewport: ViewportDimensions,
  cropBoxRatio = CROP_BOX_RATIO,
): CropLayout {
  const cropSize = Math.floor(Math.min(viewport.width, viewport.height) * cropBoxRatio);
  const cropLeft = (viewport.width - cropSize) / 2;
  const cropTop = (viewport.height - cropSize) / 2;
  const minSide = Math.min(state.naturalWidth, state.naturalHeight);
  const cropNaturalSide = minSide / state.zoom;
  const scale = cropNaturalSide > 0 ? cropSize / cropNaturalSide : 1;
  const viewCenterX = viewport.width / 2;
  const viewCenterY = viewport.height / 2;
  const imageWidth = state.naturalWidth * scale;
  const imageHeight = state.naturalHeight * scale;
  const imageX = viewCenterX - state.centerX * scale;
  const imageY = viewCenterY - state.centerY * scale;

  return {
    cropSize,
    cropLeft,
    cropTop,
    scale,
    imageX,
    imageY,
    imageWidth,
    imageHeight,
  };
}

/**
 * Pan the image by `(deltaX, deltaY)` viewport CSS pixels.
 * Dragging the image right (`deltaX > 0`) shifts the crop window left over the image.
 */
export function panCrop(
  state: CropState,
  deltaX: number,
  deltaY: number,
  viewport: ViewportDimensions,
  cropBoxRatio = CROP_BOX_RATIO,
): CropState {
  const { scale } = computeCropLayout(state, viewport, cropBoxRatio);
  if (scale <= 0) return state;
  return clampCropState({
    ...state,
    centerX: state.centerX - deltaX / scale,
    centerY: state.centerY - deltaY / scale,
  });
}

/**
 * Zoom to `targetZoom`, optionally keeping the natural image point under `anchor`
 * (in viewport CSS pixels) stationary.
 */
export function zoomCrop(
  state: CropState,
  targetZoom: number,
  options: {
    viewport?: ViewportDimensions;
    anchor?: Point;
    minZoom?: number;
    maxZoom?: number;
    cropBoxRatio?: number;
  } = {},
): CropState {
  const { viewport, anchor, minZoom = MIN_ZOOM, maxZoom = MAX_ZOOM, cropBoxRatio = CROP_BOX_RATIO } = options;
  const newZoom = clamp(targetZoom, minZoom, maxZoom);

  if (!viewport || !anchor) {
    return clampCropState({ ...state, zoom: newZoom }, minZoom, maxZoom);
  }

  const oldLayout = computeCropLayout(state, viewport, cropBoxRatio);
  const newLayout = computeCropLayout({ ...state, zoom: newZoom }, viewport, cropBoxRatio);
  if (oldLayout.scale <= 0 || newLayout.scale <= 0) {
    return clampCropState({ ...state, zoom: newZoom }, minZoom, maxZoom);
  }

  const viewCenterX = viewport.width / 2;
  const viewCenterY = viewport.height / 2;
  const imagePointX = state.centerX + (anchor.x - viewCenterX) / oldLayout.scale;
  const imagePointY = state.centerY + (anchor.y - viewCenterY) / oldLayout.scale;

  return clampCropState(
    {
      ...state,
      zoom: newZoom,
      centerX: imagePointX - (anchor.x - viewCenterX) / newLayout.scale,
      centerY: imagePointY - (anchor.y - viewCenterY) / newLayout.scale,
    },
    minZoom,
    maxZoom,
  );
}

/**
 * Convert the crop state to integer `{ left, top, width, height }` coordinates
 * in the natural image's pixel space, guaranteed to stay within image bounds.
 */
export function getCropCoordinates(state: CropState): CropCoordinates {
  const naturalWidth = Math.max(1, Math.round(state.naturalWidth));
  const naturalHeight = Math.max(1, Math.round(state.naturalHeight));
  const minSide = Math.min(naturalWidth, naturalHeight);
  const clamped = clampCropState(state);
  const side = Math.max(1, Math.min(Math.round(minSide / clamped.zoom), naturalWidth, naturalHeight));
  const left = clamp(Math.round(clamped.centerX - side / 2), 0, naturalWidth - side);
  const top = clamp(Math.round(clamped.centerY - side / 2), 0, naturalHeight - side);

  return {
    left,
    top,
    width: side,
    height: side,
  };
}

export function isDefaultCropState(state: CropState): boolean {
  const epsilon = 1e-3;
  return (
    Math.abs(state.zoom - MIN_ZOOM) < epsilon &&
    Math.abs(state.centerX - state.naturalWidth / 2) < epsilon &&
    Math.abs(state.centerY - state.naturalHeight / 2) < epsilon
  );
}
