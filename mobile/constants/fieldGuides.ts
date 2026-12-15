import { labels, rejection } from '../services/domain.ts';

type Guide = {
  cue: string;
  signs: string;
  inspect: string;
  lookAlikes: string;
  reference?: { label: string; url: `https://${string}` };
};

const citrusGuide = { label: 'UF/IFAS · Citrus disease identification', url: 'https://ask.ifas.ufl.edu/publication/CH159' } as const;
const earlyGuide = { label: 'University of Minnesota Extension · Early blight', url: 'https://extension.umn.edu/agriculture/specialty-crops/vegetable-farming/disease-management/early-blight-in-tomato-and-potato' } as const;
const lateGuide = { label: 'University of Minnesota Extension · Late blight', url: 'https://extension.umn.edu/agriculture/specialty-crops/vegetable-farming/disease-management/late-blight' } as const;
const rustGuide = { label: 'Oklahoma State Extension · Wheat rust identification', url: 'https://extension.okstate.edu/fact-sheets/identifying-rust-diseases-of-wheat-and-barley' } as const;

const guides: Record<string, Guide> = {
  Chilli___White_Spot: {
    cue: 'Pale or white marks that stay visible when the light changes.',
    signs: 'Note whether the marks are flat, raised, or powdery. White Spot is the model’s dataset label. Pale marks alone do not identify a cause.',
    inspect: 'Look at the same area on both sides of the leaf and compare neighboring leaves.',
    lookAlikes: 'Glare and surface residue can look white in a photo. Pepper powdery mildew can appear as a pale coating underneath the leaf.',
    reference: { label: 'UC IPM · Pepper powdery mildew comparison', url: 'https://ipm.ucanr.edu/agriculture/peppers/powdery-mildew/' },
  },
  Citrus___Black_Spot: {
    cue: 'Small dark-edged spots, sometimes with a gray center.',
    signs: 'Look for discrete, round spots with dark margins and lighter centers. Leaf symptoms of citrus black spot can be uncommon.',
    inspect: 'Compare mature leaves from different branches. Look at both sides in diffuse light.',
    lookAlikes: 'Other citrus spotting can have a similar outline. Note whether a spot is raised or flat and avoid using fruit lesions as a leaf scan.',
    reference: citrusGuide,
  },
  Citrus___Canker: {
    cue: 'Raised, rough spots that may have a yellow ring.',
    signs: 'Look for corky bumps with a dark center. A yellow ring can be visible around some spots.',
    inspect: 'Turn the leaf over and see whether raised spots line up on both sides. Compare nearby leaves.',
    lookAlikes: 'Flat leaf spots and irregular scars can look similar in a distant photo. Side lighting makes raised texture easier to see.',
    reference: citrusGuide,
  },
  Citrus___Greening: {
    cue: 'Uneven yellow-green blotches across the center vein.',
    signs: 'Compare the two halves of a mottled leaf. Blotches that differ on each side of the main vein are a visual clue.',
    inspect: 'Compare leaves from the affected branch with healthy-looking leaves elsewhere on the tree.',
    lookAlikes: 'Nutrient-related yellowing may be more symmetrical. Retake the image if shadows or strong backlighting cross the leaf.',
    reference: { label: 'UF/IFAS · Citrus greening visual signs', url: 'https://gardeningsolutions.ifas.ufl.edu/care/pests-and-diseases/diseases/citrus-greening-faq/' },
  },
  Potato___Early_Blight: {
    cue: 'Brown spots with dark rings like a target.',
    signs: 'Look for round to irregular brown patches with rings inside them. Older tissue may yellow around the spots.',
    inspect: 'Start with older lower leaves and compare leaves above them for early signs.',
    lookAlikes: 'Compare against diffuse wet-looking patches. A distant or blurry photo can hide the rings.',
    reference: earlyGuide,
  },
  Potato___Late_Blight: {
    cue: 'Irregular wet-looking patches that can turn brown.',
    signs: 'Look for irregular dark patches with diffuse edges. In humid conditions, a pale fuzzy margin may appear on the underside.',
    inspect: 'Check leaflet tips and edges, then turn the leaf over to see the edge of a patch.',
    lookAlikes: 'Water droplets and glare can mimic wet-looking areas. Early blight often shows dark rings instead.',
    reference: lateGuide,
  },
  Tomato___Leaf_Blight: {
    cue: 'Dark patches or browned areas spreading across a leaflet.',
    signs: 'Check whether the patch has clear rings or a diffuse, wet-looking margin. The model groups tomato leaf blight under one label.',
    inspect: 'Compare older lower leaves and upper growth. Record the shape and edge of the damaged area.',
    lookAlikes: 'Septoria often creates smaller, discrete pale-centered spots. Lighting, overlapping leaves, and dry leaf edges can hide useful details.',
    reference: { label: 'Maryland Extension · Common tomato problems', url: 'https://www.extension.umd.edu/resource/key-common-problems-tomatoes' },
  },
  Tomato___Septoria_Leaf_Spot: {
    cue: 'Small round spots with pale centers and dark edges.',
    signs: 'Look for small circular spots with gray or tan centers. A close view may reveal tiny dark dots within a spot.',
    inspect: 'Start on the older lower leaves and then compare several neighboring leaflets.',
    lookAlikes: 'Early blight often forms larger marks with rings. A single blurred spot can also resemble bacterial spotting.',
    reference: { label: 'Maryland Extension · Septoria leaf spot', url: 'https://extension.umd.edu/resource/septoria-leaf-spot-tomatoes' },
  },
  Wheat___Brown_Rust: {
    cue: 'Scattered orange-brown raised dots on the leaf blade.',
    signs: 'Look for small rounded orange or reddish-brown raised spots scattered across the leaf.',
    inspect: 'Compare several blades and check both leaf surfaces. Look at where the spots sit in relation to the veins.',
    lookAlikes: 'Yellow rust tends to follow the veins in stripes. Loose soil and shadows can look like scattered dots from a distance.',
    reference: rustGuide,
  },
  Wheat___Yellow_Rust: {
    cue: 'Yellow-orange spots aligned along the veins.',
    signs: 'Look for raised yellow to orange spots in lines. On younger leaves, the pattern may be less distinct.',
    inspect: 'Follow the veins along several blades, checking leaves at different heights.',
    lookAlikes: 'Brown rust more often forms scattered orange spots. Streaks without raised spots may reflect other stress.',
    reference: rustGuide,
  },
};

export const guideClasses = labels.filter((id) => id !== rejection);
export const healthyGuide: Guide = {
  cue: 'Compare a green leaf with nearby foliage.',
  signs: 'Look for color and texture typical of nearby leaves of the same age.',
  inspect: 'Compare both sides of several leaves and check new and older growth.',
  lookAlikes: 'A single healthy-looking leaf can miss early or hidden signs. Shade and glare also change how color appears.',
};

export function fieldGuide(id: string) {
  if (!guideClasses.includes(id)) return undefined;
  return id.endsWith('___Healthy') ? healthyGuide : guides[id];
}
