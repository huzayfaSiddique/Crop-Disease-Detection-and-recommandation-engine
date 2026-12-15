import { createContext, useContext, useEffect, useState, type PropsWithChildren } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { mode } from '../services/config';
import { checkConnection } from '../services/providers';
import { colors, sizes, space, type } from '../theme';
import { Action } from './Action';

type Status = 'checking' | 'online' | 'offline';
const Connection = createContext<{ status: Status; retry: () => void }>({ status: 'checking', retry: () => {} });

export function ConnectionProvider({ children }: PropsWithChildren) {
  const [status, setStatus] = useState<Status>('checking');
  const [request, setRequest] = useState(0);

  useEffect(() => {
    if (mode === 'mock') return;
    let current: AbortController | null = null;
    function check() {
      if (current) return;
      const controller = new AbortController();
      current = controller;
      checkConnection(controller.signal).then(
        () => { if (!controller.signal.aborted) setStatus('online'); },
        () => { if (!controller.signal.aborted) setStatus('offline'); },
      ).finally(() => { current = null; });
    }
    check();
    const timer = setInterval(check, 30_000);
    return () => {
      clearInterval(timer);
      current?.abort();
    };
  }, [request]);

  return <Connection.Provider value={{ status, retry: () => setRequest((n) => n + 1) }}>{children}</Connection.Provider>;
}

export function useConnection() {
  return useContext(Connection);
}

export function ConnectionStatus({ alertOnly = false }: { alertOnly?: boolean }) {
  const { status, retry } = useConnection();
  const offline = mode !== 'mock' && status === 'offline';
  if (alertOnly && !offline) return null;

  const label = mode === 'mock' ? 'Demo mode'
    : offline ? 'Scanner offline' : status === 'online' ? 'Scan service ready' : 'Checking scan service';

  return (
    <View style={[styles.card, offline && styles.error]}>
      <Text accessibilityLiveRegion="polite" role="status" style={[type.row, offline && styles.errorText]}>{label}</Text>
      <Text style={type.body}>
        {mode === 'mock' ? 'Demo scans use sample results. Your photo stays on this device.'
          : offline ? 'The model service is unavailable. You can still browse crops and preview a photo.'
          : 'The scanner sends your photo to the model service when you select Analyze.'}
      </Text>
      {offline && <View style={styles.retry}><Action label="Check connection" variant="text" onPress={retry} /></View>}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: space.xs },
  error: { padding: space.md, backgroundColor: colors.errorSurface, borderRadius: sizes.radius },
  errorText: { color: colors.error },
  retry: { alignSelf: 'flex-start' },
});
