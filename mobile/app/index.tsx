import { useCallback } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { Image, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { Action } from '../components/Action';
import { ConnectionStatus } from '../components/ConnectionStatus';
import { CropCarousel } from '../components/CropCarousel';
import { Icon, type IconName } from '../components/Icon';
import { Interactive } from '../components/Interactive';
import { PhotoActions } from '../components/PhotoActions';
import { Screen } from '../components/Screen';
import { crops } from '../constants/crops';
import { catalogue, cropName } from '../services/domain';
import { useScan } from '../state/Scan';
import { colors, panel, sizes, space, type } from '../theme';

const checklist = [
  { label: 'Daylight', icon: 'sun' },
  { label: 'Plain background', icon: 'frame' },
  { label: 'Single leaf in focus', icon: 'leaf' },
] as const satisfies readonly { label: string; icon: IconName }[];

export default function Home() {
  const router = useRouter();
  const { scanCrop } = useLocalSearchParams<{ scanCrop?: string }>();
  const selected = crops.find((crop) => crop.name === scanCrop)?.name;
  const { setPhoto, setOutcome } = useScan();
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;

  useFocusEffect(
    useCallback(() => {
      setPhoto(null);
      setOutcome(null);
    }, [setPhoto, setOutcome]),
  );

  return (
    <Screen wide>
      <View style={[styles.hero, wide && styles.columns]}>
        <View style={[panel, styles.scan, wide && styles.scanWide]}>
          <Text accessibilityRole="header" style={[type.title, wide && styles.display]}>
            {selected ? `Scan a ${selected} leaf` : 'Check a crop leaf'}
          </Text>
          <Text style={type.body}>Upload one leaf to see a possible match and what to check next.</Text>
          <ConnectionStatus alertOnly />
          <PhotoActions cropHint={selected} />
          {selected && <Action label="Choose a different crop" variant="text"
            onPress={() => router.setParams({ scanCrop: '' })} />}
        </View>
        <View style={[panel, styles.checklist, wide && styles.checklistWide]}>
          <View style={styles.checkHeading}>
            <Image accessible={false} source={require('../assets/leaf-example.jpg')} style={styles.reference} />
            <View style={styles.checkTitle}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>Quick capture guide</Text>
              <View style={styles.qualityList}>
                {checklist.map(({ label, icon }) => (
                  <View key={label} style={styles.quality}>
                    <Icon name={icon} color={colors.accent} size={15} />
                    <Text style={type.small}>{label}</Text>
                  </View>
                ))}
              </View>
            </View>
          </View>
        </View>
      </View>

      <View style={styles.crops}>
        <View style={styles.sectionHeading}>
          <Text accessibilityRole="header" aria-level={2} style={type.section}>Supported crops</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="See all crops"
            onPress={() => router.navigate('/library')} style={styles.all}>
            <Text style={styles.allText}>See all</Text><Icon name="arrow" size={16} color={colors.accent} />
          </Pressable>
        </View>
        <CropCarousel contentStyle={styles.slider}>
          {crops.map(({ name, photo }) => {
            const count = catalogue.filter((id) => cropName(id) === name).length;
            return (
              <Interactive key={name} accessibilityRole="button" accessibilityLabel={'Explore ' + name}
                onPress={() => router.navigate({ pathname: '/library', params: { crop: name } })}
                style={({ pressed, hovered }) => [
                  styles.crop, width >= 1080 && styles.desktopCrop, (pressed || hovered) && styles.highlight,
                ]}>
                <Image accessible={false} source={photo} resizeMode="cover" style={styles.cropPhoto} />
                <View style={styles.cropText}>
                  <Text style={type.row}>{name}</Text>
                  <Text style={type.small}>{count} {count === 1 ? 'condition' : 'conditions'}</Text>
                </View>
              </Interactive>
            );
          })}
        </CropCarousel>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { gap: space.sm },
  columns: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  scan: { gap: space.md },
  scanWide: { flex: 1.3, minWidth: 0 },
  display: { fontSize: 44, lineHeight: 50, letterSpacing: -0.88 },
  checklist: { paddingVertical: space.sm },
  checklistWide: { flex: 1, minWidth: 0 },
  checkHeading: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  checkTitle: { flex: 1, gap: space.xs },
  reference: { width: 52, height: 52, borderRadius: sizes.thumbnailRadius },
  qualityList: { flexDirection: 'row', flexWrap: 'wrap', columnGap: space.md, rowGap: 2 },
  quality: { gap: space.xs, flexDirection: 'row', alignItems: 'center' },
  highlight: { backgroundColor: colors.positiveSurface },
  crops: { marginTop: space.md, paddingBottom: space.md },
  sectionHeading: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' },
  all: { minHeight: sizes.target, paddingHorizontal: space.sm, alignItems: 'center', flexDirection: 'row', gap: space.xs },
  allText: { ...type.small, color: colors.accent, fontWeight: '700' },
  slider: { gap: space.sm, paddingBottom: space.sm, paddingHorizontal: 2, paddingRight: space.md },
  crop: { width: 128, flexShrink: 0, backgroundColor: colors.paper, borderRadius: sizes.radius, borderWidth: 1, borderColor: colors.border },
  desktopCrop: { width: 198 },
  cropPhoto: { width: '100%', height: 70, borderTopLeftRadius: sizes.radius - 1, borderTopRightRadius: sizes.radius - 1 },
  cropText: { padding: space.sm, gap: 2 },
});
