import React from 'react';
import { Dimensions, Platform, StyleSheet, Text, View, type StyleProp, type TextStyle, type ViewStyle } from 'react-native';
import { colors, css, text } from '../lib/theme';

type Content = { children: React.ReactNode; style?: StyleProp<TextStyle> };

function Heading({ level, children, style }: Content & { level: number }) {
  return (
    <Text role="heading" {...{ 'aria-level': level }} style={[styles.heading, style]}>
      {children}
    </Text>
  );
}

// Smaller on a narrow phone, so that there is room for the word "Supermaratontabellen". See .title in app/+html.tsx.
const TITLE_SIZE = Platform.OS === 'web' ? 36 : Math.min(36, Math.floor(Dimensions.get('window').width * 0.088));

/** The name of the page. There is one on every page. */
export function Title({ style, ...props }: Content) {
  return <Heading level={1} style={[text(TITLE_SIZE, 700, colors.ink, 1.08), css('title'), style]} {...props} />;
}

/** Above a part of the page, with something small to the right if there is a note */
export function SectionTitle({ children, note }: { children: React.ReactNode; note?: string }) {
  return (
    <View style={styles.section}>
      <Heading level={2} style={[text(22, 700, colors.ink, 1.2), styles.grow]}>{children}</Heading>
      {note && <Text style={text(14, 400, colors.muted)}>{note}</Text>}
    </View>
  );
}

/** What the page is about, under its name */
export function Intro({ children, style }: Content) {
  return <Text style={[text(17, 400, colors.muted), style]}>{children}</Text>;
}

export function Paragraph({ children, style }: Content) {
  return <Text role={'paragraph' as 'none'} style={[text(16, 400, colors.ink, 1.5), style]}>{children}</Text>;
}

/** A grey box */
export function Card({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

const styles = StyleSheet.create({
  heading: { letterSpacing: -0.4 },
  section: { flexDirection: 'row', alignItems: 'baseline', gap: 12, marginBottom: 6 },
  grow: { flex: 1 },
  card: { backgroundColor: colors.surface, borderRadius: 20, padding: 18, gap: 8 },
});
