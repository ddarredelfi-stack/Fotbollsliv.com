import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { colors } from '../lib/theme';
import { Notice } from './Notice';

/** What is around the pages in the apps. The site has Frame.web.tsx. */
export function Frame() {
  const [isLoaded, error] = useFonts({
    'Fotbollsliv-400': require('../assets/fonts/Fotbollsliv-400.ttf'),
    'Fotbollsliv-500': require('../assets/fonts/Fotbollsliv-500.ttf'),
    'Fotbollsliv-650': require('../assets/fonts/Fotbollsliv-650.ttf'),
    'Fotbollsliv-700': require('../assets/fonts/Fotbollsliv-700.ttf'),
    'Fotbollsliv-800': require('../assets/fonts/Fotbollsliv-800.ttf'),
    'Fotbollsliv-heading': require('../assets/fonts/Fotbollsliv-heading.ttf'),
    'Fotbollsliv-numbers': require('../assets/fonts/Fotbollsliv-numbers.ttf'),
  });
  if (!isLoaded && !error) return null;

  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.white } }} />
      <Notice />
    </>
  );
}
