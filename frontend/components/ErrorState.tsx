import { useQueryClient } from '@tanstack/react-query';
import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { errorMessage } from '../lib/errors';
import { bleed, colors, css, text, vw } from '../lib/theme';
import { Button } from './Press';
import { Shirt } from './Shirt';
import { Heading, Title } from './Texts';

/** Something is missing: a shirt without a number, and what to do about it. It can be all of the page, or a part of it. */
export function Missing({ title, about, shirt = 'empty', isPage, children }: {
  title: string; about: string; shirt?: string; isPage?: boolean; children?: React.ReactNode;
}) {
  return (
    <View style={[styles.box, css(isPage ? 'free gone' : 'free'), !isPage && [styles.part, bleed, css('gone-part')]]}>
      <Shirt of={shirt} isFirst={isPage} style={isPage ? [styles.shirt, css('gone-shirt')] : styles.small} />
      {isPage ? <Title style={styles.title}>{title}</Title> : <Heading level={2} size={33} style={styles.title}>{title}</Heading>}
      <Text style={[text(17, 400, colors.onSurface, 1.5), styles.about, css('intro')]}>{about}</Text>
      {children}
    </View>
  );
}

/** Shown instead of the data when it could not be loaded */
export function ErrorState({ error, title = 'Det gick inte att hämta sidan' }: { error: unknown; title?: string }) {
  const queryClient = useQueryClient();
  return (
    <View role="alert" testID="error-state">
      <Missing title={title} about={errorMessage(error)}>
        <Button title="Försök igen" onPress={() => queryClient.invalidateQueries()} style={styles.button} testID="retry-btn" />
      </Missing>
    </View>
  );
}

const WIDTHS = [62, 48, 71, 55, 66, 44, 58, 50]; // Percent

/** Rows without anything in them, where the rows with teams or players soon will be */
export function Loading({ title = 'Hämtar uppgifterna.' }: { title?: string }) {
  return (
    <View style={styles.loading} testID="loading">
      <Text role="status" style={text(16, 400, colors.muted)}>{title}</Text>
      {WIDTHS.map((width) => (
        <View key={width} style={[styles.row, css('pulse')]} aria-hidden>
          <Shirt of="empty-row" style={styles.mini} />
          <View style={styles.name}>
            <View style={[styles.bar, { width: `${width}%` }]} />
            <View style={[styles.bar, styles.lower, { width: `${width * 0.6}%` }]} />
          </View>
          <View style={[styles.bar, { width: 52 }]} />
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    alignItems: 'center',
    paddingTop: Platform.OS === 'web' ? 84 : 24,
    paddingHorizontal: 20,
    paddingBottom: 40,
    backgroundColor: colors.surface,
  },
  part: { marginTop: 26, paddingTop: 34 },
  shirt: { width: vw(76, 440) },
  small: { width: 200 },
  title: { marginTop: 22, textAlign: 'center' },
  about: { marginTop: 12, maxWidth: 520, textAlign: 'center' },
  button: { marginTop: 18 },
  loading: { marginTop: 22, gap: 4 },
  row: {
    flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 66, borderBottomWidth: 1, borderBottomColor: colors.line,
  },
  mini: { width: 50 },
  name: { flex: 1 },
  bar: { height: 16, borderRadius: 8, backgroundColor: colors.surface },
  lower: { height: 11, marginTop: 8 },
});
