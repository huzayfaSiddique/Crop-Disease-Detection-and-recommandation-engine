import type { PropsWithChildren } from 'react';
import { usePathname, useRouter } from 'expo-router';
import { Platform, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Brand } from './Brand';
import { useConnection } from './ConnectionStatus';
import { Icon } from './Icon';
import { Interactive } from './Interactive';
import { mode } from '../services/config';
import { colors, sizes, space, type } from '../theme';

const tabs = [
  { label: 'Scan', path: '/', icon: 'scan' },
  { label: 'Crops', path: '/library', icon: 'book' },
  { label: 'Tips', path: '/help', icon: 'info' },
] as const;

export function AppShell({ children }: PropsWithChildren) {
  const pathname = usePathname();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { status } = useConnection();
  const desktop = Platform.OS === 'web' && width >= 768;
  const active = pathname === '/library' || pathname === '/disease-details'
    ? '/library' : pathname === '/help' ? '/help' : '/';
  const label = mode === 'mock' ? 'Demo mode' : status === 'offline' ? 'Offline' : null;

  const navigation = (
    <View style={[styles.tabs, desktop ? styles.desktopTabs : styles.mobileTabs]} accessibilityRole="tablist">
      {tabs.map((tab) => {
        const selected = tab.path === active;
        return (
          <Interactive
            key={tab.path}
            accessibilityRole="tab"
            accessibilityState={{ selected }}
            aria-selected={selected}
            accessibilityLabel={tab.label}
            onPress={() => {
              if (tab.path === '/' && pathname !== '/') router.dismissTo('/');
              else if (!selected) router.navigate(tab.path);
            }}
            style={({ pressed, hovered }) => [
              styles.tab, !desktop && styles.mobileTab, (pressed || hovered) && styles.hover,
              selected && styles.selected,
            ]}
          >
            <Icon name={tab.icon} color={selected ? colors.accent : colors.muted} size={20} />
            <Text style={[type.small, styles.tabLabel, selected && styles.activeLabel]}>{tab.label}</Text>
          </Interactive>
        );
      })}
    </View>
  );

  return (
    <View style={styles.shell}>
      <SafeAreaView edges={['top', 'left', 'right']} style={styles.bar}>
        <View style={styles.barInner}>
          <Brand />
          {desktop && navigation}
          {label && <Text style={[type.small, styles.mode, status === 'offline' && styles.offline]}>{label}</Text>}
        </View>
      </SafeAreaView>
      <View style={styles.router}>{children}</View>
      {!desktop && (
        <SafeAreaView edges={['bottom', 'left', 'right']} style={styles.bottom}>{navigation}</SafeAreaView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  shell: { flex: 1, backgroundColor: colors.canvas },
  router: { flex: 1 },
  bar: { backgroundColor: colors.paper, borderColor: colors.border, borderBottomWidth: 1, zIndex: 2 },
  barInner: { width: '100%', maxWidth: sizes.wideMax, minHeight: 60, alignSelf: 'center', paddingHorizontal: space.page,
    paddingVertical: space.xs, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.sm },
  mode: { color: colors.accent, backgroundColor: colors.positiveSurface, paddingVertical: 4, paddingHorizontal: space.sm,
    borderRadius: 100, fontWeight: '700', flexShrink: 1, textAlign: 'center' },
  offline: { backgroundColor: colors.errorSurface, color: colors.error },
  tabs: { flexDirection: 'row', alignItems: 'stretch' },
  desktopTabs: { gap: space.sm },
  bottom: { backgroundColor: colors.paper, borderColor: colors.border, borderTopWidth: 1 },
  mobileTabs: { paddingHorizontal: space.sm, paddingVertical: space.xs, gap: space.xs },
  tab: { minHeight: sizes.target, minWidth: sizes.target, paddingHorizontal: space.md, paddingVertical: space.xs,
    borderRadius: sizes.radius, gap: space.sm, flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
  mobileTab: { flex: 1, flexDirection: 'column', gap: 2, paddingHorizontal: space.xs },
  tabLabel: { fontWeight: '600', flexShrink: 1, textAlign: 'center' },
  hover: { backgroundColor: colors.canvas },
  selected: { backgroundColor: colors.positiveSurface },
  activeLabel: { color: colors.accent },
});
