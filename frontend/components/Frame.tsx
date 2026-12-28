import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { colors } from '../lib/theme';

/** What is around the pages in the apps. The site has Frame.web.tsx. */
export function Frame() {
  const [isLoaded, error] = useFonts({
    'FamiljenGrotesk-400': require('../assets/fonts/FamiljenGrotesk-400.ttf'),
    'FamiljenGrotesk-500': require('../assets/fonts/FamiljenGrotesk-500.ttf'),
    'FamiljenGrotesk-600': require('../assets/fonts/FamiljenGrotesk-600.ttf'),
    'FamiljenGrotesk-700': require('../assets/fonts/FamiljenGrotesk-700.ttf'),
  });
  if (!isLoaded && !error) return null;

  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.white } }} />
    </>
  );
}
