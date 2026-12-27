import { Stack } from 'expo-router';
import Head from 'expo-router/head';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import { Platform, View, StyleSheet } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { AuthProvider } from '../lib/auth';
import { isRejected } from '../lib/errors';
import { NotificationProvider } from '../lib/notifications';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failures, error) => failures < 2 && !isRejected(error),
      staleTime: 1000 * 60 * 5,
    },
  },
});

export default function RootLayout() {
  // Without this the icons are missing in the exported HTML, which then does not match the page (React error 418)
  useFonts(Ionicons.font);

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <NotificationProvider>
          <View style={styles.container}>
            {Platform.OS === 'web' && (
              <Head>
                <title>Fotbollsliv.com – Sveriges nationella super-maratontabell</title>
              </Head>
            )}
            <StatusBar style="light" />
            <Stack
            screenOptions={{
              headerShown: false,
              contentStyle: { backgroundColor: '#0a1628' },
            }}
          >
            <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
            <Stack.Screen name="jamfor" options={{ headerShown: false, presentation: 'card' }} />
            <Stack.Screen name="blogg" options={{ headerShown: false, presentation: 'card' }} />
            <Stack.Screen name="kontakt" options={{ headerShown: false, presentation: 'card' }} />
            <Stack.Screen name="login" options={{ headerShown: false, presentation: 'card' }} />
            <Stack.Screen name="team" options={{ headerShown: false, presentation: 'card' }} />
            <Stack.Screen name="om" options={{ headerShown: false, presentation: 'card' }} />
          </Stack>
          </View>
        </NotificationProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a1628',
  },
});
