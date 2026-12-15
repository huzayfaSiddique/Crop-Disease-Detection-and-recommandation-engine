import { useCallback, useRef, useState } from 'react';
import { Linking } from 'react-native';
import { useFocusEffect, usePathname, useRouter } from 'expo-router';
import { useScan } from '../state/Scan';
import {
  CameraPermission,
  release,
  selectPhoto,
  photoFromDrop,
  photoFromSample,
  type Source,
} from '../services/photo';
import { messages, ScanError } from '../services/domain';
import type { Crop } from '../constants/crops';

export function usePhotoActions(cropHint?: Crop['name']) {
  const { setPhoto, setOutcome } = useScan();
  const path = usePathname(),
    router = useRouter();
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState(''),
    [settings, setSettings] = useState(false);
  const ticket = useRef(0),
    locked = useRef(false);
  useFocusEffect(
    useCallback(() => {
      setBusy(false);
      setMessage('');
      setSettings(false);
      return () => {
        ticket.current++;
        locked.current = false;
      };
    }, []),
  );
  async function load(read: () => ReturnType<typeof selectPhoto>, sample = false) {
    if (locked.current) return;
    const current = ++ticket.current;
    locked.current = true;
    setBusy(true);
    setMessage('');
    setSettings(false);
    try {
      const next = await read();
      if (!next) return;
      if (current !== ticket.current) {
        release(next.uri);
        return;
      }
      setPhoto(next, cropHint);
      setOutcome(null);
      if (path === '/uncertain') router.dismissTo('/preview');
      else if (path !== '/preview') router.navigate('/preview');
    } catch (e) {
      if (current !== ticket.current) return;
      setMessage(
        sample ? 'This sample photo could not be opened. Try again or choose another sample.'
          : e instanceof CameraPermission
          ? e.message
          : e instanceof ScanError
            ? messages.invalid
            : 'This photo source could not open. Try again or choose a different source.',
      );
      setSettings(e instanceof CameraPermission && e.permanent);
    } finally {
      if (current === ticket.current) {
        locked.current = false;
        setBusy(false);
      }
    }
  }
  function openSettings() {
    Linking.openSettings().catch(() =>
      setMessage(
        'Open Settings on your phone and allow camera access for this app.',
      ),
    );
  }
  return {
    busy, message, settings, openSettings,
    choose: (source: Source) => load(() => selectPhoto(source)),
    drop: (file: File) => load(() => photoFromDrop(file)),
    sample: (moduleId: number, crop: Crop['name']) => load(() => photoFromSample(moduleId, crop), true),
  };
}
