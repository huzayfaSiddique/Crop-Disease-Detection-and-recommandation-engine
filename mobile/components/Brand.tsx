import { StyleSheet, Text, View } from 'react-native';
import { Icon } from './Icon';
import { colors, space } from '../theme';

export function Brand() {
  return (
    <View style={styles.brand}>
      <Icon name="scan" color={colors.accent} size={30} />
      <Text style={styles.wordmark}>CropTriage</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  brand: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexShrink: 1 },
  wordmark: { fontWeight: '800', color: colors.primary, fontSize: 20, letterSpacing: -0.55, flexShrink: 1 },
});
