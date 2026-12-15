import * as Picker from 'expo-image-picker';
import { File as NativeFile, FileMode } from 'expo-file-system';
import { Platform } from 'react-native';
import { imageFormat, ScanError, type Photo } from './domain';

export type Source = 'camera' | 'gallery';
export class CameraPermission extends Error {
  permanent: boolean;
  constructor(permanent: boolean) {
    super(
      'Allow camera access to take a photo, or choose one from your gallery.',
    );
    this.permanent = permanent;
  }
}
export function release(uri: string) {
  if (uri.startsWith('blob:')) URL.revokeObjectURL(uri);
}
export async function selectPhoto(source: Source): Promise<Photo | null> {
  if (source === 'camera' && Platform.OS !== 'web') {
    const p = await Picker.requestCameraPermissionsAsync();
    if (!p.granted) throw new CameraPermission(!p.canAskAgain);
  }
  const options: Picker.ImagePickerOptions = {
    mediaTypes: ['images'],
    allowsEditing: false,
    quality: 1,
  };
  const result =
    source === 'camera'
      ? await Picker.launchCameraAsync(options)
      : await Picker.launchImageLibraryAsync(options);
  if (result.canceled) return null;
  const a = result.assets[0];
  try {
    if (!a.width || !a.height || Math.max(a.width, a.height) > 8192)
      throw new ScanError('invalid');
    let bytes: Uint8Array, size: number;
    if (a.file) {
      size = a.file.size;
      bytes = new Uint8Array(await a.file.slice(0, 12).arrayBuffer());
    } else {
      const f = new NativeFile(a.uri);
      size = f.size;
      const handle = f.open(FileMode.ReadOnly);
      try {
        bytes = await handle.readBytes(12);
      } finally {
        handle.close();
      }
    }
    return {
      ...imageFormat(size, bytes),
      uri: a.uri,
      file: a.file,
      width: a.width,
      height: a.height,
    };
  } catch {
    release(a.uri);
    throw new ScanError('invalid');
  }
}
