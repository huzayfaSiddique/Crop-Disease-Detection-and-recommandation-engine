import { useCallback } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { Action } from '../components/Action';
import { Flow, Heading, HomeAction } from '../components/LeafUI';
import { PhotoStage } from '../components/PhotoStage';
import { Screen } from '../components/Screen';
import { mode } from '../services/config';
import { useScan } from '../state/Scan';
import { panel, space, type } from '../theme';

export default function Analyzing() {
  const { photo, options, outcome, cancel, pending } = useScan();
  const router = useRouter();

  useFocusEffect(useCallback(() => () => cancel(), [cancel]));
  useFocusEffect(
    useCallback(() => {
      if (!outcome) return;
      const accepted = 'prediction' in outcome && ['disease', 'healthy'].includes(outcome.prediction.kind);
      router.replace(accepted ? '/result' : '/uncertain');
    }, [outcome, router]),
  );

  return (
    <Screen>
      {photo && (pending || outcome) ? (
        <View style={[panel, styles.panel]}>
          <PhotoStage photo={photo} label="Leaf photo being analyzed" height={236} focused={options.focused} pending />
          <Heading>Analyzing photo</Heading>
          {options.crop && <Text style={type.small}>{options.crop} · {options.focused ? 'Closer view' : 'Full photo'}</Text>}
          <Text style={type.body}>{mode === 'mock' ? 'Preparing a simulated result.' : 'Looking for a match in the crop model.'}</Text>
          <Action
            label="Cancel analysis"
            onPress={() => {
              cancel();
              router.dismissTo('/preview');
            }}
          />
        </View>
      ) : (
        <Flow>
          <Heading>Choose a leaf photo first</Heading>
          <HomeAction />
        </Flow>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  panel: { gap: space.md },
});
