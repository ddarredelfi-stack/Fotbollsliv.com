import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useQueryClient } from '@tanstack/react-query';
import { errorMessage } from '../lib/errors';

/** Shown instead of the data when it could not be loaded */
export function ErrorState({ error }: { error: unknown }) {
  const queryClient = useQueryClient();

  return (
    <View style={styles.container} testID="error-state">
      <Ionicons name="cloud-offline-outline" size={40} color="#6b7280" />
      <Text style={styles.text}>{errorMessage(error)}</Text>
      <TouchableOpacity style={styles.button} onPress={() => queryClient.invalidateQueries()} testID="retry-btn">
        <Text style={styles.buttonText}>Försök igen</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    paddingHorizontal: 32,
    paddingVertical: 48,
    gap: 16,
  },
  text: {
    color: '#9ca3af',
    fontSize: 15,
    lineHeight: 22,
    textAlign: 'center',
  },
  button: {
    backgroundColor: '#ffc107',
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 8,
  },
  buttonText: {
    color: '#0a1628',
    fontSize: 14,
    fontWeight: 'bold',
  },
});
