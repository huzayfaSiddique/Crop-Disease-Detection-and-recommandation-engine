import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { colors } from '../theme';

import { ScanProvider } from '../state/Scan';

export default function RootLayout() {
  return (
    <ScanProvider>
      <StatusBar style="light" />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.paper },
        }}
      />
    </ScanProvider>
  );
}
