import { Image, Pressable, StyleSheet, Text } from 'react-native';
import type { Crop } from '../constants/crops';
import { colors, sizes, space, type } from '../theme';
import { Icon } from './Icon';

export function CropRow({ crop, onPress }: { crop: Crop; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={`Browse ${crop.name} diseases`}
    onPress={onPress} style={({ pressed }) => [styles.row, pressed && styles.pressed]}>
    <Image accessible={false} source={crop.photo} resizeMode="cover" style={styles.photo} />
    <Text style={[type.row, styles.name]}>{crop.name}</Text><Icon name="arrow" size={14} />
  </Pressable>;
}
const styles = StyleSheet.create({
  row: { minHeight: sizes.target, paddingVertical: 2, paddingRight: space.sm,
    flexDirection: 'row', gap: space.md, alignItems: 'center', borderTopWidth: 1, borderColor: colors.line },
  photo: { width: 66, height: 46, borderRadius: sizes.thumbnailRadius },
  name: { flex: 1 }, pressed: { backgroundColor: colors.positiveSurface },
});
