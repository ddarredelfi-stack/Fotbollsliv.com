import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { dayAndTime } from '../lib/format';
import type { TeamShirt } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { Heading } from './Texts';
import { DARK_WALL, Wall, WallText } from './Wall';

export interface Article {
  id: string;
  source: string;
  title: string;
  summary: string;
  link: string;
  published: string;
  /** The ids of the teams in the headline */
  teams: string[];
}

export interface NewsAnswer {
  items: Article[];
  sources: { name: string }[];
  /** What it takes to show the shirts of the teams in the headlines */
  teams: Record<string, TeamShirt>;
}

type TeamsById = NewsAnswer['teams'];

const about = ({ source, published }: Article) => [source, dayAndTime(published)].filter(Boolean).join(', ');

/** Links to articles in other papers, with the shirt of the team that the headline is about */
export function NewsList({ items, teams, isWide, testID }: {
  items: Article[];
  teams: TeamsById;
  /** In two columns, when the list has all of the page for itself */
  isWide?: boolean;
  testID: string;
}) {
  if (!items.length) return null;
  return (
    <View role="list" style={isWide && [styles.wide, css('news-more')]}>
      {items.map((item, i) => (
        <View role="listitem" key={item.id}>
          <Press href={item.link} style={[styles.item, css('news-item')]} testID={`${testID}-${i}`}>
            <Shirt of={teams[item.teams[0]]?.shirt ?? 'empty-row'} size="row" style={styles.small} />
            <View style={styles.words}>
              <Text style={[text(18, 700, colors.ink, 1.27), css('news-title hover')]}>{item.title}</Text>
              <Text style={text(14, 400, colors.muted)}>{about(item)}</Text>
            </View>
          </Press>
        </View>
      ))}
    </View>
  );
}

/** The largest headline on the page, on the wall of the team */
export function TopNews({ item, teams, level, testID }: { item: Article; teams: TeamsById; level: number; testID: string }) {
  const team = teams[item.teams[0]];
  const wall = team ?? DARK_WALL;
  return (
    <Wall of={wall} href={item.link} style={[styles.top, css('top-news')]} testID={testID}>
      <Shirt of={team?.shirt ?? 'own'} shadow style={[styles.shirt, css('top-news-shirt')]} />
      <WallText of={wall} style={css('top-news-text')}>
        <Heading level={level} size={31} color={wall.wall_text} style={css('top-news-title hover-heading')}>{item.title}</Heading>
        <Text style={[text(15, 500, wall.wall_text, 1.5), styles.source, css('top-news-source')]}>{about(item)}</Text>
      </WallText>
    </Wall>
  );
}

/** As high as the news, until they are here */
export function NewsPlaceholder({ rows, isWide }: { rows: number; isWide?: boolean }) {
  return (
    <View style={[styles.gap, css(isWide ? 'pulse news-first' : 'pulse')]} aria-hidden>
      <View style={[styles.top, styles.waiting, css('top-news')]} />
      <View>
        {Array.from({ length: rows }, (_, i) => (
          <View key={i} style={[styles.item, css('news-item')]}>
            <Shirt of="empty-row" size="row" style={styles.small} />
            <View style={styles.words}><View style={styles.line} /><View style={[styles.line, styles.short]} /></View>
          </View>
        ))}
      </View>
    </View>
  );
}

/** What to show in the largest place: the first that is about a team, since there is a shirt for it */
export function topAndRest(items: Article[]): [Article | undefined, Article[]] {
  const top = items.find((item) => item.teams.length) ?? items[0];
  return [top, items.filter((item) => item !== top)];
}

const styles = StyleSheet.create({
  wide: { borderTopColor: colors.line },
  item: { flexDirection: 'row', gap: 14, paddingVertical: 15, borderBottomWidth: 1, borderBottomColor: colors.line },
  small: { width: 50, alignSelf: 'flex-start' },
  words: { flex: 1, minWidth: 0, gap: 4 },
  top: { minHeight: 440, borderRadius: 18, ...(Platform.OS !== 'web' && { width: '100%' }) },
  shirt: { position: 'absolute', width: 300, right: -34, top: 18 },
  source: { marginTop: 10 },
  gap: { marginTop: 14 },
  waiting: { backgroundColor: colors.surface },
  line: { height: 18, borderRadius: 8, backgroundColor: colors.surface },
  short: { width: '55%', height: 12, marginTop: 8 },
});
