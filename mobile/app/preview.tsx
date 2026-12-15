import { useCallback, useRef, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { Choice } from '../components/Choice';
import { PhotoActions } from '../components/PhotoActions';
import { PhotoCropEditor } from '../components/PhotoCropEditor';
import { PhotoStage } from '../components/PhotoStage';
import { Body, Flow, Heading, HomeAction, Notice } from '../components/LeafUI';
import { useScan } from '../state/Scan';
import { mode } from '../services/config';
import { crops } from '../constants/crops';
import { colors, panel, sizes, space, type } from '../theme';

const names = [null, ...crops.map((crop) => crop.name)];

export default function Preview() {
  const { photo, originalPhoto, photoEdit, setPhotoEdit, options, setOptions, start, pending, cancel, outcome } = useScan();
  const router = useRouter();
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;
  const columns = width < 340 || fontScale > 1.3 ? 2 : 3;
  const rows = Array.from({ length: names.length / columns }, (_, row) =>
    names.slice(row * columns, (row + 1) * columns));
  const [loaded, setLoaded] = useState('');
  const [failed, setFailed] = useState('');
  const [editing, setEditing] = useState(false);
  const ownsScan = useRef(false);

  useFocusEffect(useCallback(() => () => {
    setEditing(false);
    if (ownsScan.current) {
      ownsScan.current = false;
      cancel();
    }
  }, [cancel]));

  useFocusEffect(useCallback(() => {
    if (!ownsScan.current || !outcome) return;
    ownsScan.current = false;
    const accepted = 'prediction' in outcome && ['disease', 'healthy'].includes(outcome.prediction.kind);
    router.navigate(accepted ? '/result' : '/uncertain');
  }, [outcome, router]));

  if (!photo) {
    return <Screen><Flow><Heading>Choose a photo</Heading><PhotoActions /><HomeAction /></Flow></Screen>;
  }

  if (editing && originalPhoto) {
    return <PhotoCropEditor key={originalPhoto.uri} photo={originalPhoto} previous={photoEdit} wide={wide}
      onCancel={() => setEditing(false)}
      onApply={(edit) => {
        setPhotoEdit(edit);
        setEditing(false);
      }} />;
  }

  const needsCrop = options.focused && !options.crop;
  const photoReady = loaded === photo.uri && failed !== photo.uri;

  function cancelScan() {
    ownsScan.current = false;
    cancel();
  }

  return (
    <Screen wide={wide}>
      <Flow>
        <View style={styles.heading}>
          <Heading>Review photo</Heading>
          {wide && <View style={styles.back}><HomeAction label="Start over" /></View>}
        </View>
        <View style={[styles.layout, wide && styles.columns]}>
          <View style={[styles.mediaCard, wide && styles.media]}>
            <PhotoStage key={photo.uri} photo={photo} label="Your selected photo" height={wide ? 400 : 196}
              focused={options.focused && photoReady} pending={pending}
              onReady={() => setLoaded(photo.uri)} onFail={() => setFailed(photo.uri)} />
            {options.focused && (
              <Text style={[type.small, styles.legend]}>Solid: 70% center · Dashed: 85% center</Text>
            )}
            <View style={styles.photoTools}>
              <View style={styles.photoDetails}>
                <Text style={type.row}>{photoEdit ? 'Cropped photo' : photo.sampleCrop ? `Sample photo · ${photo.sampleCrop}` : 'Selected photo'}</Text>
                <Text style={type.small}>{photo.width} × {photo.height} px</Text>
              </View>
              <Action label={photoEdit ? 'Edit crop' : 'Crop photo'} icon="crop"
                disabled={!photoReady || pending} onPress={() => setEditing(true)} />
            </View>
            {photoEdit && (
              <Action label="Use original photo" variant="text" disabled={pending} onPress={() => setPhotoEdit(null)} />
            )}
          </View>
          <View style={[panel, styles.controls, wide && styles.side]}>
            {failed === photo.uri && <Notice warning>This photo could not be opened.</Notice>}
            <View style={styles.section}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>Analysis view</Text>
              <View style={styles.optionRow}>
                <Choice label={photoEdit ? 'Cropped photo' : 'Full photo'} selected={!options.focused} disabled={pending}
                  onPress={() => setOptions({ ...options, focused: false })} icon="gallery" tile />
                <Choice label="Closer view" selected={options.focused} disabled={pending}
                  onPress={() => setOptions({ ...options, focused: true })} icon="scan" tile />
              </View>
              <Body>{options.focused
                ? 'Checks two areas at the center of the photo. Choose the crop below.'
                : photoEdit ? 'Checks the area you kept.'
                : 'Checks the entire photo.'}</Body>
            </View>
            <View style={styles.section}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>Crop type</Text>
              <Text style={type.small}>{options.focused
                ? needsCrop ? 'Choose a crop to analyze the closer view.' : `${options.crop} selected for this scan.`
                : 'Choose a crop, or use Auto.'}</Text>
              {rows.map((row) => (
                <View key={row[0] ?? 'auto'} style={styles.optionRow}>
                  {row.map((name) => (
                    <Choice key={name ?? 'auto'} label={name ?? 'Auto'} selected={options.crop === name && !needsCrop}
                      disabled={pending || (options.focused && name == null)}
                      onPress={() => setOptions({ ...options, crop: name })} tile />
                  ))}
                </View>
              ))}
            </View>
            {pending ? (
              <Action label="Cancel analysis" onPress={cancelScan} />
            ) : (
              <View style={styles.section}>
                <Action label={options.focused ? 'Analyze closer view' : 'Analyze leaf'}
                  hint={needsCrop ? 'Select the crop to continue.' : undefined} icon="scan" variant="primary"
                  disabled={!photoReady || needsCrop} onPress={() => {
                    if (start()) ownsScan.current = true;
                  }} />
                <Text style={type.small}>
                  {mode === 'mock' ? 'Demo mode keeps your photo on this device.'
                    : photoEdit ? 'Only the cropped image is sent for analysis.'
                    : 'Your photo is sent to the scan service when you analyze it.'}
                </Text>
                <PhotoActions intent="replace" cropHint={options.crop ?? undefined} />
              </View>
            )}
          </View>
        </View>
        {!wide && <View style={styles.back}><HomeAction label="Start over" /></View>}
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  heading: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center' },
  back: { alignSelf: 'flex-start' },
  layout: { gap: space.md },
  columns: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  media: { flex: 1.35, minWidth: 0 },
  side: { flex: 1, minWidth: 0 },
  mediaCard: { backgroundColor: colors.paper, borderWidth: 1, borderColor: colors.border, borderRadius: sizes.cardRadius, padding: space.sm },
  photoTools: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: space.sm, padding: space.sm },
  photoDetails: { flexGrow: 1, flexShrink: 1 },
  controls: { gap: space.md },
  section: { gap: space.sm },
  optionRow: { flexDirection: 'row', gap: space.sm },
  legend: { marginTop: space.sm, paddingHorizontal: space.sm },
});
