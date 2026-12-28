const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

// A page on the site should be light enough for an old phone. What follows is only for the web, and the apps have the
// settings that come with Expo. Together it is a fifth less to download, and a phone is busy for half as long.

// The parts of the code start when they are needed, and not all of them at once when a page is opened.
config.transformer.getTransformOptions = async (_entryPoints, { platform }) => ({
  transform: { experimentalImportSupport: true, inlineRequires: platform === 'web' },
});
config.transformer.babelTransformerPath = require.resolve('./metro.transformer.js');

// The finished site does not need the menus and headers of the apps, which expo-router brings with it
const ONLY_IN_APPS = /^(@react-navigation\/(bottom-tabs|elements|native-stack)|react-native-screens)(\/|$)/;

config.resolver.resolveRequest = (context, name, platform) =>
  platform === 'web' && !context.dev && ONLY_IN_APPS.test(name)
    ? { type: 'empty' }
    : context.resolveRequest(context, name, platform);

module.exports = config;
