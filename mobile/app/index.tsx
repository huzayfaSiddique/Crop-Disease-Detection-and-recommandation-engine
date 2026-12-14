import { useCallback } from 'react';
import { useScan } from '../state/Scan';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { PhotoActions } from '../components/PhotoActions';
import { CropRow } from '../components/CropRow';
import { crops } from '../constants/crops';
import { space, type } from '../theme';

export default function Home() {
  const router = useRouter();
  const { setPhoto, setOutcome } = useScan();
  useFocusEffect(
    useCallback(() => {
      setPhoto(null);
      setOutcome(null);
    }, [setPhoto, setOutcome]),
  );
  return (
    <Screen home>
      <Text accessibilityRole="header" style={type.title}>
        {'Check your\ncrop leaves'}
      </Text>
      <Text style={[type.body, styles.intro]}>
        Scan a leaf for signs of disease. No crop selection needed.
      </Text>
      <View style={styles.actions}>
        <PhotoActions />
        <Action
          label="How to take a clear photo"
          icon="info"
          variant="guide"
          onPress={() => router.navigate('/photo-selection')}
        />
      </View>
      <Text accessibilityRole="header" style={[type.section, styles.heading]}>
        Browse diseases by crop
      </Text>
      {crops.map((crop) => (
        <CropRow
          key={crop.name}
          crop={crop}
          onPress={() =>
            router.navigate({
              pathname: '/library',
              params: { crop: crop.name },
            })
          }
        />
      ))}
      <Action
        label="Disease library"
        icon="book"
        variant="library"
        onPress={() => router.navigate('/library')}
      />
    </Screen>
  );
}
const styles = StyleSheet.create({
  intro: { marginTop: space.md, marginBottom: space.lg },
  actions: { gap: space.sm },
  heading: { marginTop: space.lg, marginBottom: space.sm },
});
