import { useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, Text, View } from 'react-native';
import Svg, { Path, Rect } from 'react-native-svg';
import { colors, sizes, space, type } from '../theme';
import type { Photo } from '../services/domain';

type Props = {
  photo: Photo;
  height: number;
  focused?: boolean;
  pending?: boolean;
  onReady?: () => void;
  onFail?: () => void;
  label: string;
};

export function PhotoStage({ photo, focused, pending, onReady, onFail, height, label }: Props) {
  const [area, setArea] = useState({ width: 0, height: 0 });
  const [decoded, setDecoded] = useState<{ width: number; height: number }>();
  const source = decoded ?? photo;
  const fit = Math.min(area.width / source.width, area.height / source.height);

  function frame(fraction: number) {
    const width = source.width * fit * fraction;
    const height = source.height * fit * fraction;
    return { x: (area.width - width) / 2, y: (area.height - height) / 2, width, height };
  }

  // The API checks two centered windows after applying image orientation.
  const inner = frame(0.70);
  const outer = frame(0.85);
  const { x, y, width, height: frameHeight } = inner;
  const right = x + width;
  const bottom = y + frameHeight;
  const corner = Math.min(14, width / 4, frameHeight / 4);
  const mask = `M0 0H${area.width}V${area.height}H0Z M${x} ${y}H${right}V${bottom}H${x}Z`;
  const brackets = [
    `M${x + corner} ${y}H${x}v${corner}`,
    `M${right - corner} ${y}H${right}v${corner}`,
    `M${x} ${bottom - corner}V${bottom}h${corner}`,
    `M${right} ${bottom - corner}V${bottom}h-${corner}`,
  ].join(' ');

  return (
    <View style={[styles.stage, { height }]}
      onLayout={({ nativeEvent: { layout } }) => setArea({ width: layout.width, height: layout.height })}>
      <Image
        accessible accessibilityLabel={label} source={{ uri: photo.uri }} resizeMode="contain"
        style={styles.photo}
        onLoad={({ nativeEvent: { source } }) => {
          if (source?.width > 0 && source?.height > 0) setDecoded(source);
          onReady?.();
        }}
        onError={onFail}
      />
      {focused && fit > 0 && (
        <View pointerEvents="none" style={StyleSheet.absoluteFill} accessible={false}>
          <Svg width={area.width} height={area.height} aria-hidden>
            <Path d={mask} fill="rgba(13, 21, 18, 0.55)" fillRule="evenodd" />
            <Rect {...outer} stroke="#86EFAC" strokeWidth={1} strokeDasharray={[5, 4]} fill="none" />
            <Path d={brackets} stroke="#FFFFFF" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" fill="none" />
          </Svg>
        </View>
      )}
      {pending && (
        <View style={styles.overlay}>
          <View style={styles.busy} accessibilityRole="progressbar" accessibilityLabel="Analyzing leaf">
            <ActivityIndicator color={colors.paper} />
            <Text accessibilityLiveRegion="polite" style={styles.busyText}>Analyzing leaf…</Text>
          </View>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  stage: { position: 'relative', backgroundColor: colors.studio, borderRadius: sizes.cardRadius, overflow: 'hidden' },
  photo: { width: '100%', height: '100%' },
  overlay: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(13, 21, 18, 0.42)',
    alignItems: 'center', justifyContent: 'center', padding: space.md },
  busy: { backgroundColor: colors.studio, padding: space.md, borderRadius: sizes.radius,
    flexDirection: 'row', alignItems: 'center', gap: space.sm },
  busyText: { ...type.row, flexShrink: 1, color: colors.paper },
});
