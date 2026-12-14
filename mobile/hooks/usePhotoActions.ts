import { useCallback, useRef, useState } from 'react';
import { Linking } from 'react-native';
import { useFocusEffect, usePathname, useRouter } from 'expo-router';
import { useScan } from '../state/Scan';
import {
  CameraPermission,
  release,
  selectPhoto,
  type Source,
} from '../services/photo';
import { messages, ScanError } from '../services/domain';

export function usePhotoActions() {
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
  async function choose(source: Source) {
    if (locked.current) return;
    const current = ++ticket.current;
    locked.current = true;
    setBusy(true);
    setMessage('');
    setSettings(false);
    try {
      const next = await selectPhoto(source);
      if (!next) return;
      if (current !== ticket.current) {
        release(next.uri);
        return;
      }
      setPhoto(next);
      setOutcome(null);
      if (path !== '/preview') router.navigate('/preview');
    } catch (e) {
      if (current !== ticket.current) return;
      setMessage(
        e instanceof CameraPermission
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
  return { busy, message, settings, choose, openSettings };
}
