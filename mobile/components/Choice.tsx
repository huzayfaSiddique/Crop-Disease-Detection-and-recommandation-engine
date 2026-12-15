import { StyleSheet, Text } from 'react-native';
import { colors, sizes, space, type } from '../theme';
import { Interactive } from './Interactive';

export function Choice({ label, selected, disabled, segment, onPress }: {
  label: string; selected: boolean; disabled?: boolean; segment?: boolean; onPress: () => void;
}) {
  return (
    <Interactive
      accessibilityRole="button" accessibilityState={{ selected }} aria-pressed={selected}
      disabled={disabled} onPress={onPress}
      style={({ pressed, hovered }) => [styles.pill, segment && styles.segment,
        (pressed || hovered) && styles.tinted, selected && styles.selected, disabled && styles.disabled]}
    >
      <Text style={[type.small, styles.label, selected && styles.active]}>{label}</Text>
    </Interactive>
  );
}

const styles = StyleSheet.create({
  pill: { minWidth: sizes.target, minHeight: sizes.target, borderRadius: 100, borderWidth: 1,
    borderColor: colors.border, backgroundColor: colors.paper, alignItems: 'center', justifyContent: 'center',
    paddingVertical: space.xs, paddingHorizontal: space.md },
  segment: { flex: 1, borderRadius: 10, borderColor: 'transparent', backgroundColor: 'transparent', paddingHorizontal: space.sm },
  tinted: { backgroundColor: colors.positiveSurface },
  selected: { backgroundColor: colors.positiveSurface, borderColor: colors.accent },
  disabled: { opacity: 0.65 },
  active: { color: colors.accent, fontWeight: '700' },
  label: { textAlign: 'center', flexShrink: 1, color: colors.ink },
});
