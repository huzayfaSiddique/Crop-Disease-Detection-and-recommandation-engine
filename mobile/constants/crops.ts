export const crops = [
  { name: 'Chilli', photo: require('../assets/crops/chilli.jpg') },
  { name: 'Citrus', photo: require('../assets/crops/citrus.jpg') },
  { name: 'Potato', photo: require('../assets/crops/potato.jpg') },
  { name: 'Tomato', photo: require('../assets/crops/tomato.jpg') },
  { name: 'Wheat', photo: require('../assets/crops/wheat.jpg') },
] as const;
export type Crop = (typeof crops)[number];

export const cropSamples = crops.map(({ name, photo }) => ({
  name,
  photo: name === 'Tomato' ? require('../assets/leaf-example.jpg') : photo,
}));
