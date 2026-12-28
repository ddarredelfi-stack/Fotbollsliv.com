import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import React, { useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { goBack } from '../lib/navigation';
import { colors, PAGE_PADDING, text } from '../lib/theme';
import { Icon } from './Icon';
import type { PageProps } from './Page.web';
import { Press } from './Press';
import { SeasonPicker } from './SeasonPicker';

/** A page in the apps. The site has Page.web.tsx. */
export function Page({ children, withSeasons, isTab }: PageProps) {
  const queryClient = useQueryClient();
  const [isRefreshing, setIsRefreshing] = useState(false);

  const refresh = async () => {
    setIsRefreshing(true);
    await queryClient.invalidateQueries();
    setIsRefreshing(false);
  };

  return (
    <SafeAreaView style={styles.screen} edges={['top', 'left', 'right']}>
      <View style={styles.bar}>
        {isTab ? (
          <Press onPress={() => router.navigate('/')} aria-label="Fotbollsliv, till startsidan">
            <Text style={[text(22, 700), styles.logo]}>fotbollsliv</Text>
          </Press>
        ) : (
          <Press style={styles.back} onPress={goBack} aria-label="Tillbaka" testID="back-btn">
            <Icon name="back" />
          </Press>
        )}
        {withSeasons && <SeasonPicker />}
      </View>
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        refreshControl={<RefreshControl refreshing={isRefreshing} onRefresh={refresh} tintColor={colors.ink} />}
      >
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  bar: {
    minHeight: 56,
    paddingHorizontal: PAGE_PADDING,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  logo: { letterSpacing: -0.9 },
  back: { width: 44, height: 44, marginLeft: -12, alignItems: 'center', justifyContent: 'center' },
  content: { paddingHorizontal: PAGE_PADDING, paddingTop: 12, paddingBottom: 40, gap: 32 },
});
