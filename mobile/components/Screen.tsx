import type { PropsWithChildren } from 'react';
import { useRouter } from 'expo-router';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { colors, sizes, space, type } from '../theme';
import { Icon } from './Icon';

export function Screen({ children, home = false }: PropsWithChildren<{ home?: boolean }>) {
  const router = useRouter();
  function navigate() {
    if (home) router.navigate('/library');
    else if (router.canGoBack()) router.back();
    else router.replace('/');
  }
  return <View style={styles.page}>
    <SafeAreaView edges={['top','left','right']} style={styles.brandBand}>
      <View style={styles.header}>
        <View style={styles.brand}><View style={styles.mark}><Icon name="leaf" color={colors.primary} /></View>
          <Text style={styles.brandText}>CropTriage</Text></View>
        <Pressable accessibilityRole="button" onPress={navigate} style={({ pressed }) =>
          [styles.headerLink, pressed && styles.pressed]}>
          <Icon name={home ? 'book' : 'back'} color={colors.paper} />
          <Text style={styles.linkText}>{home ? 'Library' : 'Back'}</Text>
        </Pressable>
      </View>
    </SafeAreaView>
    <SafeAreaView edges={['left','right','bottom']} style={styles.page}>
      <ScrollView contentContainerStyle={styles.content}>{children}</ScrollView>
    </SafeAreaView>
  </View>;
}
const width = { width: '100%', maxWidth: sizes.contentMax, alignSelf: 'center' } as const;
const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.paper }, brandBand: { backgroundColor: colors.primary },
  header: { ...width, minHeight: 66, paddingHorizontal: space.page, paddingVertical: space.sm,
    flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: space.sm },
  brand: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexShrink: 1 },
  mark: { width: sizes.brandMark, height: sizes.brandMark, borderRadius: sizes.brandMark / 2,
    alignItems: 'center', justifyContent: 'center', backgroundColor: colors.paper },
  brandText: { ...type.section, color: colors.paper, flexShrink: 1, letterSpacing: -0.8 },
  headerLink: { minHeight: sizes.target, flexDirection: 'row', alignItems: 'center', gap: space.sm },
  linkText: { ...type.small, color: colors.paper }, pressed: { opacity: 0.75 },
  content: { ...width, padding: space.page },
});
