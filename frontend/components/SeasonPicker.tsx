import React, { useState } from 'react';
import { Modal, ScrollView, StyleSheet, Text } from 'react-native';
import { useSeason } from '../lib/seasons';
import { colors, text } from '../lib/theme';
import { Icon } from './Icon';
import { Press } from './Press';

/** For the apps. The site has SeasonPicker.web.tsx. */
export function SeasonPicker() {
  const { season, seasons, choose } = useSeason();
  const [isOpen, setIsOpen] = useState(false);
  if (!season) return null;
  return (
    <>
      <Press style={styles.button} onPress={() => setIsOpen(true)} testID="season-picker">
        <Text style={text(15, 500, colors.muted)}>Säsongen {season}</Text>
        <Icon name="down" size={16} color={colors.muted} />
      </Press>
      <Modal visible={isOpen} transparent animationType="fade" onRequestClose={() => setIsOpen(false)}>
        <Press style={styles.background} aria-label="Stäng" onPress={() => setIsOpen(false)}>
          <ScrollView style={styles.list}>
            {seasons.map((year) => (
              <Press
                key={year}
                style={styles.year}
                onPress={() => {
                  setIsOpen(false);
                  choose(year);
                }}
              >
                <Text style={text(17, year === season ? 700 : 400)}>Säsongen {year}</Text>
              </Press>
            ))}
          </ScrollView>
        </Press>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  button: { flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 44 },
  background: { flex: 1, justifyContent: 'center', padding: 32, backgroundColor: 'rgba(20, 24, 31, 0.5)' },
  list: { flexGrow: 0, maxHeight: 480, borderRadius: 20, backgroundColor: colors.white },
  year: { minHeight: 52, paddingHorizontal: 20, justifyContent: 'center' },
});
