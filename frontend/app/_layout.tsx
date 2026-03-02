import { Stack } from 'expo-router';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StatusBar } from 'expo-status-bar';
import { View, StyleSheet } from 'react-native';
import React from 'react';
import { AuthProvider } from '../lib/auth';
import { NotificationProvider } from '../lib/notifications';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 2,
      staleTime: 1000 * 60 * 5,
    },
  },
});

export default function RootLayout() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <NotificationProvider>
          <View style={styles.container}>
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
