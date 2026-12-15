import type { PropsWithChildren } from 'react';
import { ScrollView, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { colors, sizes, space } from '../theme';

export function Screen({ children, wide = false, stickyHeaderIndices }: PropsWithChildren<{
  wide?: boolean;
  stickyHeaderIndices?: number[];
}>) {
  return (
    <SafeAreaView edges={['left', 'right']} style={styles.page}>
      <ScrollView stickyHeaderIndices={stickyHeaderIndices} contentContainerStyle={[styles.content, wide && styles.wide]}>
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.canvas },
  content: {
    alignSelf: 'center',
    width: '100%',
    maxWidth: sizes.contentMax,
    paddingHorizontal: space.page,
    paddingTop: space.lg,
    paddingBottom: space.xl,
  },
  wide: { maxWidth: sizes.wideMax },
});
