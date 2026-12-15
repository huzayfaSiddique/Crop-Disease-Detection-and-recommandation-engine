import test from 'node:test';
import assert from 'node:assert/strict';
import { adjustFrame, fitImage, fullFrame, outputSize, pixelCrop } from '../services/crop-frame.ts';

test('moves and resizes the crop without going outside the source photo', () => {
  const frame = { left: 0.25, top: 0.25, right: 0.75, bottom: 0.75 };
  assert.deepEqual(adjustFrame(frame, 'move', -0.5, 0.5),
    { left: 0, top: 0.5, right: 0.5, bottom: 1 });
  assert.deepEqual(adjustFrame(frame, 'ne', 0.4, -0.4),
    { left: 0.25, top: 0, right: 1, bottom: 0.75 });
  assert.deepEqual(pixelCrop(adjustFrame(fullFrame, 'se', -2, -2), { width: 100, height: 100 }),
    { originX: 0, originY: 0, width: 18, height: 18 });
});

test('projects portrait photo coordinates across letterboxing and preserves aspect ratio when resizing', () => {
  const source = { width: 1200, height: 2400 };
  assert.deepEqual(fitImage({ width: 320, height: 240 }, source),
    { x: 100, y: 0, width: 120, height: 240 });
  const crop = pixelCrop({ left: 0.25, top: 0.25, right: 1, bottom: 0.75 }, source);
  assert.deepEqual(crop, { originX: 300, originY: 600, width: 900, height: 1200 });
  assert.deepEqual(outputSize(crop, 800), { width: 600, height: 800 });
  assert.deepEqual(outputSize(crop, 1600), { width: 900, height: 1200 });
});
