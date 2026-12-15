import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { DropZoneProps } from './DropZone';
import { Icon } from './Icon';
import { colors, sizes, space, type } from '../theme';

export function DropZone({ children, disabled, onDrop }: DropZoneProps) {
  const [dragging, setDragging] = useState(false);
  return (
    <div
      onDragOver={(event) => {
        if (!event.dataTransfer.types.includes('Files')) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = disabled ? 'none' : 'copy';
        if (!disabled) setDragging(true);
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        const file = event.dataTransfer.files[0];
        if (!disabled && file) onDrop(file);
      }}
    >
      <View style={[styles.zone, dragging && styles.active]}>
        <View style={styles.icon}><Icon name="upload" color={colors.accent} /></View>
        <Text style={type.row}>{dragging ? 'Release to preview' : 'Drop a leaf photo here'}</Text>
        <Text style={type.small}>JPG, PNG or WebP · Up to 10 MiB</Text>
        <View style={styles.action}>{children}</View>
      </View>
    </div>
  );
}

const styles = StyleSheet.create({
  zone: { alignItems: 'center', gap: space.sm, padding: space.md, borderWidth: 1,
    borderStyle: 'dashed', borderRadius: sizes.radius, borderColor: colors.line },
  active: { backgroundColor: colors.positiveSurface, borderColor: colors.accent },
  icon: { padding: space.sm, borderRadius: sizes.radius, backgroundColor: colors.positiveSurface },
  action: { alignSelf: 'stretch', marginTop: space.xs },
});
