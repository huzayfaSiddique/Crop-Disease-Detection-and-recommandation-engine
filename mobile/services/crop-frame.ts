export type Frame = { left: number; top: number; right: number; bottom: number };
export type Handle = 'move' | 'nw' | 'ne' | 'sw' | 'se';
export type ImageSize = { width: number; height: number };
export type OutputLimit = 800 | 1600;

export const maxEditingSide = 4096;

export const fullFrame: Frame = { left: 0, top: 0, right: 1, bottom: 1 };
export const initialFrame: Frame = { left: 0.06, top: 0.06, right: 0.94, bottom: 0.94 };

const minimum = 0.18;
const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(value, max));

export function adjustFrame(frame: Frame, handle: Handle, dx: number, dy: number): Frame {
  const { left, top, right, bottom } = frame;
  if (handle === 'move') {
    const x = clamp(dx, -left, 1 - right);
    const y = clamp(dy, -top, 1 - bottom);
    return { left: left + x, top: top + y, right: right + x, bottom: bottom + y };
  }

  const west = handle.endsWith('w');
  const north = handle.startsWith('n');
  return {
    left: west ? clamp(left + dx, 0, right - minimum) : left,
    top: north ? clamp(top + dy, 0, bottom - minimum) : top,
    right: west ? right : clamp(right + dx, left + minimum, 1),
    bottom: north ? bottom : clamp(bottom + dy, top + minimum, 1),
  };
}

export function fitImage(area: ImageSize, source: ImageSize) {
  const scale = Math.min(area.width / source.width, area.height / source.height);
  const width = source.width * scale;
  const height = source.height * scale;
  return { x: (area.width - width) / 2, y: (area.height - height) / 2, width, height };
}

export function pixelCrop(frame: Frame, source: ImageSize) {
  const originX = clamp(Math.round(source.width * frame.left), 0, source.width - 1);
  const originY = clamp(Math.round(source.height * frame.top), 0, source.height - 1);
  const right = clamp(Math.round(source.width * frame.right), originX + 1, source.width);
  const bottom = clamp(Math.round(source.height * frame.bottom), originY + 1, source.height);
  return { originX, originY, width: right - originX, height: bottom - originY };
}

export function outputSize({ width, height }: ImageSize, limit: number): ImageSize {
  const scale = Math.min(1, limit / Math.max(width, height));
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}
