import * as Picker from 'expo-image-picker';
import { Asset } from 'expo-asset';
import { File as NativeFile, FileMode } from 'expo-file-system';
import { Platform } from 'react-native';
import { imageFormat, ScanError, type Photo } from './domain';
import type { Crop } from '../constants/crops';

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
export async function photoFromDrop(file: File): Promise<Photo> {
  const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const format = imageFormat(file.size, bytes);
  const uri = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = uri;
    await image.decode();
    const { naturalWidth: width, naturalHeight: height } = image;
    if (!width || !height || Math.max(width, height) > 8192) throw new ScanError('invalid');
    return { ...format, file, uri, width, height };
  } catch {
    release(uri);
    throw new ScanError('invalid');
  }
}

export async function photoFromSample(moduleId: number, sampleCrop: Crop['name']): Promise<Photo> {
  const asset = Asset.fromModule(moduleId);
  if (Platform.OS === 'web') {
    const response = await fetch(asset.uri);
    if (!response.ok) throw new Error('Sample image could not be loaded');
    const file = new File([await response.blob()], 'sample.jpg', { type: 'image/jpeg' });
    return { ...await photoFromDrop(file), sampleCrop };
  }

  // Embedded Android drawables need a cached file before a multipart upload.
  const source = Platform.OS === 'android' && !asset.uri.includes(':')
    ? new Asset({ name: asset.name, type: asset.type, uri: asset.uri, width: asset.width, height: asset.height })
    : asset;
  const { localUri, width, height } = await source.downloadAsync();
  if (!localUri || !width || !height) throw new Error('Sample image could not be loaded');
  const file = new NativeFile(localUri);
  const handle = file.open(FileMode.ReadOnly);
  try {
    const format = imageFormat(file.size, await handle.readBytes(12));
    return { ...format, uri: localUri, width, height, sampleCrop };
  } finally {
    handle.close();
  }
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
      ? await Picker.launchCameraAsync({ ...options, cameraType: Picker.CameraType.back })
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
