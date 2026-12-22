import { describe, expect, test } from 'vitest';
import {
  MAX_ZOOM,
  MIN_ZOOM,
  clampCropState,
  computeCropLayout,
  createInitialCropState,
  getCropCoordinates,
  isDefaultCropState,
  panCrop,
  zoomCrop,
} from './imageCrop';

const VIEWPORT = { width: 480, height: 320 };

describe('imageCrop', () => {
  test('creates a centered 1:1 initial crop for landscape, portrait, and square images', () => {
    expect(getCropCoordinates(createInitialCropState(800, 400))).toEqual({
      left: 200,
      top: 0,
      width: 400,
      height: 400,
    });

    expect(getCropCoordinates(createInitialCropState(400, 800))).toEqual({
      left: 0,
      top: 200,
      width: 400,
      height: 400,
    });

    expect(getCropCoordinates(createInitialCropState(512, 512))).toEqual({
      left: 0,
      top: 0,
      width: 512,
      height: 512,
    });
  });

  test('zooming in shrinks the 1:1 crop square around the current center', () => {
    const initial = createInitialCropState(800, 400);
    const zoomed = zoomCrop(initial, 2);

    expect(getCropCoordinates(zoomed)).toEqual({
      left: 300,
      top: 100,
      width: 200,
      height: 200,
    });
    expect(isDefaultCropState(initial)).toBe(true);
    expect(isDefaultCropState(zoomed)).toBe(false);
  });

  test('zoom clamps within [MIN_ZOOM, MAX_ZOOM]', () => {
    const initial = createInitialCropState(800, 800);

    expect(zoomCrop(initial, 0.25).zoom).toBe(MIN_ZOOM);
    expect(zoomCrop(initial, 10).zoom).toBe(MAX_ZOOM);
    expect(getCropCoordinates(zoomCrop(initial, 10))).toEqual({
      left: 300,
      top: 300,
      width: 200,
      height: 200,
    });
  });

  test('panning updates coordinates accurately and clamps within image bounds', () => {
    const zoomed = zoomCrop(createInitialCropState(800, 400), 2);
    const layout = computeCropLayout(zoomed, VIEWPORT);

    // Dragging the image left (negative deltaX) shifts the crop box right by 50 natural pixels.
    const pannedRight = panCrop(zoomed, -50 * layout.scale, 0, VIEWPORT);
    expect(getCropCoordinates(pannedRight)).toEqual({
      left: 350,
      top: 100,
      width: 200,
      height: 200,
    });

    // Dragging the image far to the bottom-right clamps at (left=0, top=0).
    const clampedTopLeft = panCrop(zoomed, 10000, 10000, VIEWPORT);
    expect(getCropCoordinates(clampedTopLeft)).toEqual({
      left: 0,
      top: 0,
      width: 200,
      height: 200,
    });

    // Dragging the image far to the top-left clamps at (left=600, top=200).
    const clampedBottomRight = panCrop(zoomed, -10000, -10000, VIEWPORT);
    expect(getCropCoordinates(clampedBottomRight)).toEqual({
      left: 600,
      top: 200,
      width: 200,
      height: 200,
    });
  });

  test('zooming out while panned to a corner re-clamps center inside image bounds', () => {
    const initial = createInitialCropState(800, 400);
    const corner = panCrop(zoomCrop(initial, 4), -10000, -10000, VIEWPORT);
    expect(getCropCoordinates(corner)).toEqual({
      left: 700,
      top: 300,
      width: 100,
      height: 100,
    });

    const zoomedOut = zoomCrop(corner, 1);
    const coords = getCropCoordinates(zoomedOut);
    expect(coords).toEqual({
      left: 400,
      top: 0,
      width: 400,
      height: 400,
    });
    expect(coords.left).toBeGreaterThanOrEqual(0);
    expect(coords.top).toBeGreaterThanOrEqual(0);
    expect(coords.left + coords.width).toBeLessThanOrEqual(800);
    expect(coords.top + coords.height).toBeLessThanOrEqual(400);
  });

  test('anchored zoom keeps the image pixel under the pointer stationary', () => {
    const initial = createInitialCropState(1000, 1000);
    const anchor = { x: VIEWPORT.width / 2 + 60, y: VIEWPORT.height / 2 - 40 };
    const beforeLayout = computeCropLayout(initial, VIEWPORT);
    const imgXBefore = (anchor.x - beforeLayout.imageX) / beforeLayout.scale;
    const imgYBefore = (anchor.y - beforeLayout.imageY) / beforeLayout.scale;

    const zoomed = zoomCrop(initial, 2, { viewport: VIEWPORT, anchor });
    const afterLayout = computeCropLayout(zoomed, VIEWPORT);
    const imgXAfter = (anchor.x - afterLayout.imageX) / afterLayout.scale;
    const imgYAfter = (anchor.y - afterLayout.imageY) / afterLayout.scale;

    expect(imgXAfter).toBeCloseTo(imgXBefore, 5);
    expect(imgYAfter).toBeCloseTo(imgYBefore, 5);
  });

  test('layout always covers the entire crop frame with zero gaps', () => {
    const cases = [
      createInitialCropState(800, 400),
      createInitialCropState(400, 800),
      panCrop(zoomCrop(createInitialCropState(800, 400), 3), 9999, 9999, VIEWPORT),
      panCrop(zoomCrop(createInitialCropState(800, 400), 3), -9999, -9999, VIEWPORT),
    ];

    for (const state of cases) {
      const layout = computeCropLayout(state, VIEWPORT);
      expect(layout.imageX).toBeLessThanOrEqual(layout.cropLeft + 1e-6);
      expect(layout.imageY).toBeLessThanOrEqual(layout.cropTop + 1e-6);
      expect(layout.imageX + layout.imageWidth).toBeGreaterThanOrEqual(layout.cropLeft + layout.cropSize - 1e-6);
      expect(layout.imageY + layout.imageHeight).toBeGreaterThanOrEqual(layout.cropTop + layout.cropSize - 1e-6);
    }
  });

  test('handles tiny 1x1 images and odd dimensions without exceeding bounds', () => {
    const tiny = zoomCrop(createInitialCropState(1, 1), MAX_ZOOM);
    expect(getCropCoordinates(tiny)).toEqual({ left: 0, top: 0, width: 1, height: 1 });

    const odd = clampCropState({
      naturalWidth: 101,
      naturalHeight: 51,
      centerX: 999,
      centerY: -50,
      zoom: 1.7,
    });
    const coords = getCropCoordinates(odd);
    expect(Number.isInteger(coords.left)).toBe(true);
    expect(Number.isInteger(coords.top)).toBe(true);
    expect(Number.isInteger(coords.width)).toBe(true);
    expect(coords.width).toBe(coords.height);
    expect(coords.left).toBeGreaterThanOrEqual(0);
    expect(coords.top).toBeGreaterThanOrEqual(0);
    expect(coords.left + coords.width).toBeLessThanOrEqual(101);
    expect(coords.top + coords.height).toBeLessThanOrEqual(51);
  });
});
