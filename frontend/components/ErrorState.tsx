import { useQueryClient } from '@tanstack/react-query';
import React from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { errorMessage } from '../lib/errors';
import { colors } from '../lib/theme';
import { Button } from './Press';
import { Paragraph } from './Texts';

/** Shown instead of the data when it could not be loaded */
export function ErrorState({ error }: { error: unknown }) {
  const queryClient = useQueryClient();

  return (
    <View style={styles.box} role="alert" testID="error-state">
      <Paragraph style={styles.text}>{errorMessage(error)}</Paragraph>
      <Button title="Försök igen" filled onPress={() => queryClient.invalidateQueries()} testID="retry-btn" />
    </View>
  );
}

export function Loading() {
  return (
    <View style={styles.box}>
      <ActivityIndicator color={colors.ink} aria-label="Laddar" />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { alignItems: 'center', paddingVertical: 48, paddingHorizontal: 20, gap: 16 },
  text: { textAlign: 'center' },
});
