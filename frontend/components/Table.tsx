import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { colors, css, heading, text } from '../lib/theme';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { Spoken } from './Texts';

const isWeb = Platform.OS === 'web';

/** A table with one team or player in each row. The rows are boxes next to each other and not a <table>, so that the apps
 * can have the same. Those who listen to the page are told about it as a table. */
export function Row({ children, isHeader, testID }: { children: React.ReactNode; isHeader?: boolean; testID?: string }) {
  return (
    <View role="row" style={[styles.row, isHeader && styles.header, css(isHeader ? 'table-row sticky' : 'table-row')]} testID={testID}>
      {children}
    </View>
  );
}

interface CellProps {
  children?: React.ReactNode;
  /** How wide it is, together with the class in lib/style.ts. "text" and "name" share what is left. */
  column: 'position' | 'shirt' | 'name' | 'text' | 'small' | 'matches' | 'goals' | 'results' | 'weighted' | 'change';
  isHeader?: boolean;
  /** On a phone too. There is only room for one number in each row there, and that is larger. */
  isShown?: boolean;
  /** On a phone it is only for those who listen to the page */
  isSpoken?: boolean;
  /** Not when the window is only just wide enough for a table */
  isLess?: boolean;
  /** The rows are in the order of this column */
  isSorted?: boolean;
  /** Under the number on a phone */
  note?: string;
}

export function Cell({ children, column, isHeader, isShown, isSpoken, isLess, isSorted, note }: CellProps) {
  if (!isShown && !isWeb) return null;
  const isLarge = column === 'weighted';
  const look = isHeader ? text(14, 650, colors.muted)
    : column === 'text' ? text(16, 400, colors.muted)
    : isShown || isLarge ? heading(22) : text(16);
  const classes = [
    `${column}-column`, !isShown && 'wide-text', isLess && 'less', isHeader ? 'column-title' : !isLarge && 'number',
  ].filter(Boolean).join(' ');
  return (
    <Text
      role={isHeader ? 'columnheader' : 'cell'}
      {...(isSorted && { 'aria-sort': 'descending' })}
      style={[look, styles.cell, column in styles && styles[column as 'name'], css(classes)]}
      numberOfLines={column === 'text' ? 1 : undefined}
    >
      {isSpoken ? (
        <>
          <Spoken>{children}</Spoken>
          {isWeb && <Text style={css('wide-text')} aria-hidden>{children}</Text>}
        </>
      ) : children}
      {!!note && isShown && <Text style={[text(14, 400, colors.muted, 1.3), css('narrow-text')]}>{`\n${note}`}</Text>}
    </Text>
  );
}

/** First in the row, with the place in the number on the back */
export function ShirtCell({ of, label }: { of: string; label: string }) {
  return (
    <View role="cell" style={[styles.shirt, css('shirt-column')]}><Shirt of={of} size="row" label={label} /></View>
  );
}

/** The name, with a link that covers all of the row on the site */
export function NameCell({ href, children, testID }: { href?: string; children: React.ReactNode; testID?: string }) {
  return (
    <View role="cell" style={[styles.name, css('name-column cell')]}>
      {href ? <Press href={href} style={css('stretched')} testID={testID}>{children}</Press> : children}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 66,
    paddingVertical: 5,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  header: { minHeight: 48, paddingVertical: 2, borderBottomWidth: 2, borderBottomColor: colors.ink, backgroundColor: colors.white },
  cell: { textAlign: 'right' },
  position: { width: 24 },
  shirt: { width: 50 },
  name: { flex: 1, minWidth: 0, textAlign: 'left' },
  text: { flex: 1, minWidth: 0, textAlign: 'left' },
  change: { width: 48 },
});
