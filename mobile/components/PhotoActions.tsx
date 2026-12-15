import { useEffect, useState } from 'react';
import { Image, Platform, StyleSheet, Text, View } from 'react-native';
import { Action } from './Action';
import { DropZone } from './DropZone';
import { Icon } from './Icon';
import { Interactive } from './Interactive';
import { cropSamples, type Crop } from '../constants/crops';
import { usePhotoActions } from '../hooks/usePhotoActions';
import { colors, sizes, space, type } from '../theme';

type Intent = 'start' | 'replace' | 'recover';

export function PhotoActions({ intent = 'start', cropHint }: { intent?: Intent; cropHint?: Crop['name'] }) {
  const p = usePhotoActions(cropHint);
  const [camera, setCamera] = useState(Platform.OS !== 'web');
  const [showSamples, setShowSamples] = useState(false);
  useEffect(() => {
    if (Platform.OS !== 'web' || typeof window === 'undefined' || !window.matchMedia) return;
    const pointer = window.matchMedia('(pointer: coarse)');
    const update = () => setCamera(pointer.matches);
    update();
    pointer.addEventListener('change', update);
    return () => pointer.removeEventListener('change', update);
  }, []);
  const replace = intent !== 'start';
  const cameraFirst = camera && !replace;
  const picker = (
    <Action
      label={replace ? 'Choose another photo' : cameraFirst ? 'Choose from gallery' : 'Choose a photo'}
      icon="gallery"
      variant={intent === 'replace' || cameraFirst ? 'secondary' : 'primary'}
      disabled={p.busy}
      onPress={() => p.choose('gallery')}
    />
  );
  const cameraButton = camera && (
    <Action
      label={replace ? 'Retake photo' : 'Take a photo'}
      icon="camera"
      variant={cameraFirst ? 'primary' : 'text'}
      disabled={p.busy}
      onPress={() => p.choose('camera')}
    />
  );

  return (
    <View style={styles.controls}>
      {cameraFirst && cameraButton}
      {Platform.OS === 'web' && !camera && !replace
        ? <DropZone disabled={p.busy} onDrop={p.drop}>{picker}</DropZone>
        : picker}
      {!cameraFirst && cameraButton}
      {!replace && (
        <>
          <Interactive
            accessibilityRole="button" accessibilityLabel="Try a sample photo" aria-expanded={showSamples}
            disabled={p.busy} onPress={() => setShowSamples(!showSamples)}
            style={({ pressed, hovered }) => [styles.sampleToggle, (pressed || hovered) && styles.highlight]}
          >
            <Icon name="leaf" color={colors.accent} />
            <Text style={styles.sampleLabel}>Try a sample photo</Text>
            <Text style={styles.sampleLabel}>{showSamples ? '−' : '+'}</Text>
          </Interactive>
          {showSamples && (
            <View style={styles.samples}>
              <Text style={type.small}>Choose a crop to load an example into the scan preview.</Text>
              <View style={styles.sampleGrid}>
                {cropSamples.map(({ name, photo }) => (
                  <Interactive
                    key={name} accessibilityRole="button" accessibilityLabel={'Use ' + name + ' sample'}
                    disabled={p.busy} onPress={() => p.sample(photo, name)}
                    style={({ pressed, hovered }) => [styles.sample, (pressed || hovered) && styles.highlight]}
                  >
                    <Image accessible={false} source={photo} style={styles.samplePhoto} resizeMode="cover" />
                    <Text style={type.row}>{name}</Text>
                  </Interactive>
                ))}
              </View>
              {p.busy && <Text accessibilityLiveRegion="polite" style={type.small}>Opening sample photo…</Text>}
            </View>
          )}
        </>
      )}
      {!!p.message && (
        <Text accessibilityRole="alert" style={[type.body, styles.error]}>{p.message}</Text>
      )}
      {p.settings && <Action label="Open camera settings" icon="info" onPress={p.openSettings} />}
    </View>
  );
}

const styles = StyleSheet.create({
  controls: { gap: space.sm },
  error: { color: colors.error },
  sampleToggle: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: sizes.target,
    paddingHorizontal: space.sm, borderRadius: sizes.radius },
  sampleLabel: { ...type.row, color: colors.accent, flexShrink: 1 },
  samples: { gap: space.sm },
  sampleGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  sample: { flexGrow: 1, flexBasis: 120, minHeight: sizes.target, padding: space.sm, gap: space.sm,
    flexDirection: 'row', alignItems: 'center', borderRadius: sizes.radius, borderWidth: 1, borderColor: colors.border },
  samplePhoto: { width: 36, height: 36, borderRadius: sizes.thumbnailRadius },
  highlight: { backgroundColor: colors.positiveSurface },
});
