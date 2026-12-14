import { useCallback, useEffect, useState } from 'react';
import {
  AccessibilityInfo,
  ActivityIndicator,
  Animated,
  StyleSheet,
  View,
} from 'react-native';
import { useRouter, useFocusEffect } from 'expo-router';
import { Screen } from '../components/Screen';
import {
  Body,
  Flow,
  Heading,
  LeafImage,
  HomeAction,
} from '../components/LeafUI';
import { Action } from '../components/Action';
import { mode } from '../services/config';
import { useScan } from '../state/Scan';
import { colors } from '../theme';

export default function Analyzing() {
  const { photo, outcome, cancel, pending } = useScan(),
    router = useRouter();
  const [motion, setMotion] = useState(false);
  useEffect(() => {
    let mounted = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then((v) => {
        if (mounted) setMotion(!v);
      })
      .catch(() => {});
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', (v) =>
      setMotion(!v),
    );
    return () => {
      mounted = false;
      sub.remove();
    };
  }, []);
  const [pulse] = useState(() => new Animated.Value(0.25));
  useEffect(() => {
    if (!motion) return;
    const scan = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, {
          toValue: 0.85,
          duration: 800,
          useNativeDriver: true,
        }),
        Animated.timing(pulse, {
          toValue: 0.25,
          duration: 800,
          useNativeDriver: true,
        }),
      ]),
    );
    scan.start();
    return () => scan.stop();
  }, [motion, pulse]);
  useFocusEffect(useCallback(() => () => cancel(), [cancel]));
  useFocusEffect(
    useCallback(() => {
      if (!outcome) return;
      const accepted =
        'prediction' in outcome &&
        ['disease', 'healthy'].includes(outcome.prediction.kind);
      router.replace(accepted ? '/result' : '/uncertain');
    }, [outcome, router]),
  );
  return (
    <Screen>
      <Flow>
        <Heading>Checking your leaf</Heading>
        {photo && (pending || outcome) ? (
          <>
            <View>
              <LeafImage label="Submitted leaf" source={{ uri: photo.uri }} />
              {motion && (
                <Animated.View
                  pointerEvents="none"
                  style={[styles.scanLine, { opacity: pulse }]}
                />
              )}
            </View>
            <Body>
              {mode === 'mock'
                ? 'Preparing a simulated result…'
                : 'Analyzing your leaf image…'}
            </Body>
            <ActivityIndicator
              accessibilityRole="progressbar"
              accessibilityLabel="Analysis in progress"
              animating={motion}
              color={colors.primary}
            />
            <Action
              icon="back"
              label="Cancel analysis"
              onPress={() => {
                cancel();
                router.dismissTo('/preview');
              }}
            />
          </>
        ) : (
          <>
            <Body>Choose a leaf photo to start a scan.</Body>
            <HomeAction />
          </>
        )}
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  scanLine: {
    position: 'absolute',
    top: '50%',
    left: '12%',
    right: '12%',
    height: 2,
    backgroundColor: colors.primary,
  },
});
