const expo = require('@expo/metro-config/babel-transformer');

// The index of react-native-web starts all of its parts as soon as one of them is used. Here a part starts when it is used
// itself: `export { default as View } from './exports/View'` becomes a getter.
const EXPORT = /export \{ default as (\w+) \} from ('[^']+');/g;

// Large parts that nothing on the finished site uses. If a page begins to use one it works anyway, since our own code does
// not go through the index.
const UNUSED = /^(Animated|Button|CheckBox|FlatList|Modal|PanResponder|SectionList|Switch|Touchable\w*|VirtualizedList)$/;

function withGetters(index, isDevelopment) {
  return index.replace(EXPORT, (_, name, file) =>
    UNUSED.test(name) && !isDevelopment
      ? ''
      : `Object.defineProperty(exports, '${name}', { enumerable: true, get: () => require(${file}).default });`
  );
}

module.exports = {
  ...expo,
  transform: ({ filename, src, options, ...rest }) =>
    expo.transform({
      ...rest,
      filename,
      options,
      src: filename.endsWith('react-native-web/dist/index.js') ? withGetters(src, options.dev) : src,
    }),
};
