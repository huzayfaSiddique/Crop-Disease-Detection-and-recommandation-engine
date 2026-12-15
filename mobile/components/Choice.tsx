import { StyleSheet, Text } from 'react-native';
import { colors, sizes, space, type } from '../theme';
import { Icon, type IconName } from './Icon';
import { Interactive } from './Interactive';

export function Choice({ label, selected, disabled, tile, icon, onPress }: {
  label: string; selected: boolean; disabled?: boolean; tile?: boolean; icon?: IconName; onPress: () => void;
}) {
  return (
    <Interactive
      accessibilityRole="button" accessibilityState={{ selected }} aria-pressed={selected}
      disabled={disabled} onPress={onPress}
      style={({ pressed, hovered }) => [styles.pill, tile && styles.tile, icon && styles.withIcon,
        (pressed || hovered) && styles.tinted, selected && styles.selected, disabled && styles.disabled]}
    >
      {icon && <Icon name={icon} size={19} color={selected ? colors.accent : colors.muted} />}
      <Text style={[type.small, styles.label, selected && styles.active]}>{label}</Text>
    </Interactive>
  );
}

const styles = StyleSheet.create({
  pill: { minWidth: sizes.target, minHeight: sizes.target, borderRadius: 100, borderWidth: 1,
    borderColor: colors.border, backgroundColor: colors.paper, alignItems: 'center', justifyContent: 'center',
    paddingVertical: space.xs, paddingHorizontal: space.md },
  tile: { flex: 1, minWidth: 0, borderRadius: sizes.radius, backgroundColor: colors.canvas, paddingHorizontal: space.xs },
  withIcon: { flexDirection: 'row', gap: space.xs, paddingVertical: space.sm },
  tinted: { backgroundColor: colors.positiveSurface },
  selected: { backgroundColor: colors.positiveSurface, borderColor: colors.accent },
  disabled: { opacity: 0.55 },
  active: { color: colors.accent, fontWeight: '700' },
  label: { textAlign: 'center', flexShrink: 1, color: colors.ink },
});
