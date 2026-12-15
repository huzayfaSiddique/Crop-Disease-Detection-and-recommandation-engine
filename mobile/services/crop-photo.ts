import { File as NativeFile } from 'expo-file-system';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { Platform } from 'react-native';
import { maxEditingSide, outputSize, pixelCrop, type Frame, type OutputLimit } from './crop-frame';
import type { Photo } from './domain';
import { release } from './photo';

export type PhotoEdit = { photo: Photo; frame: Frame; limit: OutputLimit };

export async function cropPhoto(source: Photo, frame: Frame, limit: OutputLimit): Promise<PhotoEdit> {
  // Use the decoded image so the crop coordinates match the oriented preview.
  const decoder = ImageManipulator.manipulate(source.uri, { maxWidth: maxEditingSide, maxHeight: maxEditingSide });
  try {
    const original = await decoder.renderAsync();
    try {
      const rect = pixelCrop(frame, original);
      const output = outputSize(rect, limit);
      const editor = ImageManipulator.manipulate(original);
      try {
        editor.crop(rect).resize(output);
        const image = await editor.renderAsync();
        try {
          const result = await image.saveAsync({ compress: 0.9, format: SaveFormat.JPEG });
          const filename = 'cropped-leaf.jpg';
          const mime = 'image/jpeg';
          try {
            const photo: Photo = { uri: result.uri, width: result.width, height: result.height,
              filename, mime, sampleCrop: source.sampleCrop };
            if (Platform.OS === 'web') {
              const response = await fetch(result.uri);
              if (!response.ok) throw new Error('Could not read the cropped image.');
              photo.file = new File([await response.blob()], filename, { type: mime });
            }
            return { photo, frame, limit };
          } catch (error) {
            release(result.uri);
            throw error;
          }
        } finally {
          image.release();
        }
      } finally {
        editor.release();
      }
    } finally {
      original.release();
    }
  } finally {
    decoder.release();
  }
}

export function releasePhotoEdit(edit: PhotoEdit) {
  if (Platform.OS === 'web') {
    release(edit.photo.uri);
    return;
  }
  try {
    new NativeFile(edit.photo.uri).delete();
  } catch {
    // The system may already have evicted a cache file.
  }
}
