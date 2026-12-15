import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { colors } from '../theme';

import { ScanProvider } from '../state/Scan';
import { AppShell } from '../components/AppShell';
import { ConnectionProvider } from '../components/ConnectionStatus';

export default function RootLayout() {
  return (
    <ScanProvider>
      <StatusBar style="dark" />
      <ConnectionProvider><AppShell><Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.canvas },
        }}
      /></AppShell></ConnectionProvider>
    </ScanProvider>
  );
}
