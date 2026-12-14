import { Pressable, StyleSheet, Text } from 'react-native';
import { colors, sizes, space, type } from '../theme';
import { Icon, type IconName } from './Icon';

type Variant = 'primary' | 'secondary' | 'guide' | 'library';
type Props = { label: string; icon: IconName; variant?: Variant; onPress: () => void; disabled?: boolean };

export function Action({ label, icon, variant = 'secondary', onPress, disabled }: Props) {
  const source = icon === 'camera' || icon === 'gallery';
  const color = disabled ? colors.disabled : variant === 'primary' ? colors.paper :
    variant === 'guide' ? colors.muted : colors.ink;
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled: !!disabled }}
    disabled={disabled} onPress={onPress} style={({ pressed }) => [
      styles.button, styles[variant], source && styles.source,
      disabled && styles.disabled, pressed && styles.pressed,
    ]}>
    <Icon name={icon} size={source ? sizes.sourceIcon : sizes.icon} color={color} />
    <Text style={[source ? type.action : type.row, styles.label, { color },
      variant === 'guide' && styles.underline]}>{label}</Text>
    {variant === 'library' && <Icon name="arrow" size={16} />}
  </Pressable>;
}
const styles = StyleSheet.create({
  button: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: sizes.action,
    paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: sizes.radius },
  source: { minHeight: sizes.source },
  label: { flex: 1 },
  primary: { backgroundColor: colors.primary, borderWidth: 2, borderColor: colors.primary },
  secondary: { backgroundColor: colors.paper, borderWidth: 2, borderColor: colors.primary },
  library: { backgroundColor: colors.amber, borderWidth: 1, borderColor: colors.amberBorder },
  guide: { minHeight: sizes.target }, underline: { textDecorationLine: 'underline' },
  disabled: { backgroundColor: colors.positiveSurface, borderColor: colors.line },
  pressed: { opacity: 0.75 },
});
