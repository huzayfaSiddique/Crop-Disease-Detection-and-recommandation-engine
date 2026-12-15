import { useCallback, useRef, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { Image, Platform, StyleSheet, Text, View, type GestureResponderEvent, type ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { Action } from './Action';
import { Choice } from './Choice';
import { Body, Flow, Heading, Notice } from './LeafUI';
import { Screen } from './Screen';
import {
  adjustFrame, fitImage, fullFrame, initialFrame, maxEditingSide, outputSize, pixelCrop,
  type Frame, type Handle, type OutputLimit,
} from '../services/crop-frame';
import { cropPhoto, releasePhotoEdit, type PhotoEdit } from '../services/crop-photo';
import type { Photo } from '../services/domain';
import { colors, panel, sizes, space, type } from '../theme';

const corners = ['nw', 'ne', 'sw', 'se'] as const;
const step = 0.05;
const pointerStyle = Platform.OS === 'web' ? { touchAction: 'none', userSelect: 'none' } as ViewStyle : undefined;
const directions = [
  { label: 'Left', dx: -step, dy: 0 },
  { label: 'Right', dx: step, dy: 0 },
  { label: 'Up', dx: 0, dy: -step },
  { label: 'Down', dx: 0, dy: step },
] as const;

export function PhotoCropEditor({ photo, previous, wide, onApply, onCancel }: {
  photo: Photo;
  previous: PhotoEdit | null;
  wide: boolean;
  onApply: (value: PhotoEdit) => void;
  onCancel: () => void;
}) {
  const [frame, setFrame] = useState(previous?.frame ?? initialFrame);
  const current = useRef(frame);
  const [limit, setLimit] = useState<OutputLimit>(previous?.limit ?? 1600);
  const [decoded, setDecoded] = useState<{ width: number; height: number }>();
  const [area, setArea] = useState({ width: 0, height: 0 });
  const [fine, setFine] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const ticket = useRef(0);
  const saving = useRef(false);
  const drag = useRef<{ handle: Handle; frame: Frame; x: number; y: number } | null>(null);
  const image = fitImage(area, decoded ?? photo);
  const rect = pixelCrop(frame, outputSize(decoded ?? photo, maxEditingSide));
  const output = outputSize(rect, limit);

  useFocusEffect(useCallback(() => {
    setBusy(false);
    return () => {
      ticket.current++;
      saving.current = false;
    };
  }, []));

  const update = useCallback((value: Frame) => {
    current.current = value;
    setFrame(value);
  }, []);

  function beginDrag(handle: Handle, { nativeEvent }: GestureResponderEvent) {
    drag.current = { handle, frame: current.current, x: nativeEvent.pageX, y: nativeEvent.pageY };
  }

  function moveDrag({ nativeEvent }: GestureResponderEvent) {
    const initial = drag.current;
    if (!initial || !image.width || !image.height) return;
    update(adjustFrame(initial.frame, initial.handle,
      (nativeEvent.pageX - initial.x) / image.width,
      (nativeEvent.pageY - initial.y) / image.height));
  }

  const dragEvents = {
    onStartShouldSetResponder: () => !saving.current,
    onResponderMove: moveDrag,
    onResponderTerminationRequest: () => false,
    onResponderRelease: () => { drag.current = null; },
    onResponderTerminate: () => { drag.current = null; },
  };

  async function apply() {
    if (saving.current || !decoded) return;
    saving.current = true;
    setBusy(true);
    setError('');
    const id = ++ticket.current;
    try {
      const edited = await cropPhoto(photo, current.current, limit);
      if (id === ticket.current) onApply(edited);
      else releasePhotoEdit(edited);
    } catch {
      if (id === ticket.current) setError('Could not prepare this crop. Try again or return to your photo.');
    } finally {
      if (id === ticket.current) {
        saving.current = false;
        setBusy(false);
      }
    }
  }

  function resize(amount: number) {
    const value = adjustFrame(current.current, 'nw', -amount, -amount);
    update(adjustFrame(value, 'se', amount, amount));
  }

  const left = Math.round(image.x + frame.left * image.width);
  const right = Math.round(image.x + frame.right * image.width);
  const top = Math.round(image.y + frame.top * image.height);
  const bottom = Math.round(image.y + frame.bottom * image.height);
  const mask = `M0 0H${area.width}V${area.height}H0Z M${left} ${top}H${right}V${bottom}H${left}Z`;

  return (
    <Screen wide={wide}>
      <Flow>
        <Heading>Crop photo</Heading>
        <Body>Drag the frame to move it. Drag a corner to keep the leaf and its markings inside.</Body>
        <View style={[styles.layout, wide && styles.columns]}>
          <View
            style={[styles.stage, { height: wide ? 430 : 270 }, wide && styles.media]}
            onLayout={({ nativeEvent: { layout } }) => setArea({
              width: Math.max(0, layout.width - 32), height: Math.max(0, layout.height - 32),
            })}
          >
            <View style={styles.inset}>
              <Image
                accessibilityLabel="Original leaf photo" source={{ uri: photo.uri }}
                resizeMode="contain" style={styles.photo}
                onLoad={({ nativeEvent: { source } }) => setDecoded(source?.width > 0 && source?.height > 0 ? source : photo)}
                onError={() => setError('This photo could not be opened.')}
              />
              {decoded && image.width > 0 && (
                <>
                  <View pointerEvents="none" style={StyleSheet.absoluteFill}>
                    <Svg width={area.width} height={area.height} aria-hidden>
                      <Path d={mask} fill="rgba(13, 21, 18, 0.57)" fillRule="evenodd" />
                    </Svg>
                  </View>
                  <View
                    testID="crop-frame"
                    style={[styles.frame, pointerStyle, {
                      left, top, width: right - left, height: bottom - top,
                    }]}
                    {...dragEvents}
                    onResponderGrant={(event) => beginDrag('move', event)}
                  />
                  {corners.map((corner) => (
                    <View
                      key={corner}
                      testID={`crop-corner-${corner}`}
                      style={[styles.handle, pointerStyle, {
                        left: (corner.endsWith('w') ? left : right) - 20,
                        top: (corner.startsWith('n') ? top : bottom) - 20,
                      }]}
                      {...dragEvents}
                      onResponderGrant={(event) => beginDrag(corner, event)}
                    >
                      <View pointerEvents="none" style={styles.dot} />
                    </View>
                  ))}
                </>
              )}
            </View>
          </View>
          <View style={[panel, styles.controls, wide && styles.side]}>
            {Math.max(rect.width, rect.height) > 800 && (
              <View style={styles.controls}>
                <Text accessibilityRole="header" aria-level={2} style={type.section}>Maximum image size</Text>
                <View style={styles.row}>
                  <Choice label="800 px" selected={limit === 800} disabled={busy} tile onPress={() => setLimit(800)} />
                  <Choice label="1,600 px" selected={limit === 1600} disabled={busy} tile onPress={() => setLimit(1600)} />
                </View>
              </View>
            )}
            <Text accessibilityLiveRegion="polite" style={type.small}>
              Output: {output.width} × {output.height} px
            </Text>
            <Action label={busy ? 'Preparing photo…' : 'Use cropped photo'} icon="check" variant="primary"
              disabled={busy || !decoded} onPress={() => void apply()} />
            {error ? <Notice warning>{error}</Notice> : null}
            <View style={styles.secondary}>
              <Action label="Cancel crop" variant="text" onPress={onCancel} />
              <Action label="Reset frame" variant="text" disabled={busy || !decoded} onPress={() => update(fullFrame)} />
            </View>
            <Action label={fine ? 'Hide fine adjustments' : 'Fine adjustments'} variant="text" disabled={busy}
              onPress={() => setFine(!fine)} />
            {fine && (
              <View style={styles.controls}>
                <Text style={type.row}>Move frame</Text>
                <View style={styles.row}>
                  {directions.map(({ label, dx, dy }) => (
                    <Choice key={label} label={label} selected={false} disabled={busy} tile
                      onPress={() => update(adjustFrame(current.current, 'move', dx, dy))} />
                  ))}
                </View>
                <Text style={type.row}>Frame size</Text>
                <View style={styles.row}>
                  <Choice label="Smaller" selected={false} disabled={busy} tile onPress={() => resize(-step)} />
                  <Choice label="Larger" selected={false} disabled={busy} tile onPress={() => resize(step)} />
                </View>
              </View>
            )}
          </View>
        </View>
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  layout: { gap: space.md },
  columns: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  stage: { position: 'relative', backgroundColor: colors.studio, borderRadius: sizes.cardRadius },
  media: { flex: 1.55, minWidth: 0 },
  side: { flex: 1, minWidth: 0 },
  inset: { position: 'absolute', top: 16, left: 16, right: 16, bottom: 16 },
  photo: { width: '100%', height: '100%' },
  frame: { position: 'absolute', borderColor: colors.paper, borderWidth: 2 },
  handle: { position: 'absolute', width: 40, height: 40, alignItems: 'center', justifyContent: 'center' },
  dot: { width: 14, height: 14, borderRadius: 4, backgroundColor: colors.paper, borderColor: colors.primary, borderWidth: 2 },
  controls: { gap: space.sm },
  secondary: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: space.xs },
  row: { flexDirection: 'row', gap: space.xs },
});
