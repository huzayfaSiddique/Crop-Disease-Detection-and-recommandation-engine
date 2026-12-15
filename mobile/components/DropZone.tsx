import type { PropsWithChildren } from 'react';

export type DropZoneProps = PropsWithChildren<{
  onDrop: (file: File) => void;
  disabled: boolean;
}>;

export function DropZone({ children }: DropZoneProps) {
  return children;
}
