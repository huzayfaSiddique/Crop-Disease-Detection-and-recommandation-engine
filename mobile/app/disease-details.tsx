import { Link, Redirect, useLocalSearchParams, useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { Action } from '../components/Action';
import { Body, Flow, Heading, LeafImage } from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { fieldGuide } from '../constants/fieldGuides';
import { condition, cropName, septoria } from '../services/domain';
import { colors, panel, space, type } from '../theme';

export default function DiseaseDetails() {
  const { id = '', from, filter } = useLocalSearchParams<{ id?: string; from?: string; filter?: string }>();
  const router = useRouter();
  const guide = fieldGuide(id);
  if (!guide) return <Redirect href="/library" />;

  const crop = cropName(id);
  const title = id.endsWith('___Healthy') ? 'Healthy leaf reference' : condition(id);
  const sections = [
    ['Visual signs to check', guide.signs],
    ['Where to inspect on the plant', guide.inspect],
    ['Look-alikes and photo confusion', guide.lookAlikes],
  ];

  return (
    <Screen>
      <Flow>
        <View style={styles.navigation}>
          <Action label={from === 'result' ? 'Back to result' : 'Back to crop library'} icon="back" variant="text"
            onPress={() => {
              if ((from === 'library' || from === 'result') && router.canGoBack()) router.back();
              else router.replace({ pathname: '/library', params: { crop: filter ?? crop } });
            }} />
        </View>
        <Text style={styles.category}>{crop} field guide</Text>
        <Heading>{title}</Heading>
        {id === septoria && <LeafImage compact label="Example of a tomato leaf with Septoria spots"
          source={require('../assets/leaf-example.jpg')} />}
        <View style={[panel, styles.profile]}>
          {sections.map(([heading, body]) => (
            <View key={heading} style={styles.section}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>{heading}</Text>
              <Body>{body}</Body>
            </View>
          ))}
          {guide.reference && (
            <Link href={guide.reference.url} style={styles.reference}>{guide.reference.label}</Link>
          )}
        </View>
        <Action label={`Scan a ${crop} leaf`} icon="scan" variant="primary"
          onPress={() => router.dismissTo({ pathname: '/', params: { scanCrop: crop } })} />
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  navigation: { alignSelf: 'flex-start' },
  category: { ...type.small, color: colors.accent, fontWeight: '700' },
  profile: { gap: space.md },
  section: { gap: space.xs },
  reference: { ...type.small, color: colors.accent, textDecorationLine: 'underline', paddingVertical: space.sm, minHeight: 48 },
});
