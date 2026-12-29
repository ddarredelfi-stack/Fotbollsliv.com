import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { place, points, seriesName } from '../lib/format';
import { teamPath, type Team, type TeamShirt } from '../lib/teams';
import { colors, css, heading, PAGE_PADDING, text } from '../lib/theme';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { Path, Svg } from './Svg';
import { Spoken } from './Texts';

const isWeb = Platform.OS === 'web';

const UP = 'M5 1.5 9 8H1Z';
const DOWN = 'M5 8.5 1 2h8Z';

/** How many places a team has climbed or dropped in a year. Nothing if the years can not be compared. */
function change({ rank, last_rank, is_new }: Team) {
  if (!last_rank) return is_new ? { words: 'Ny i tabellen', short: 'Ny', color: colors.muted } : null;
  const steps = last_rank - rank;
  if (!steps) return { words: 'Samma plats', short: '–', color: colors.muted };
  return steps > 0
    ? { words: `Upp ${steps}`, short: `${steps}`, color: colors.up, arrow: UP }
    : { words: `Ner ${-steps}`, short: `${-steps}`, color: colors.down, arrow: DOWN };
}

export function Change({ team }: { team: Team }) {
  const news = change(team);
  if (!news) return null;
  return (
    <>
      <Spoken>{news.words}</Spoken>
      <View style={styles.change} aria-hidden>
        {news.arrow && <Svg width={9} height={9} viewBox="0 0 10 10"><Path d={news.arrow} fill={news.color} /></Svg>}
        <Text style={text(14, 650, news.color)}>{news.short}</Text>
      </View>
    </>
  );
}

/** What the picture of a shirt says. The number on the back is not a text that can be read out loud. */
export const spokenPlace = ({ rank }: { rank: number }) => `Plats ${rank}.`;

/** The name and the series, on one line each */
export function TeamName({ team }: { team: Team }) {
  return (
    <>
      <Text style={[text(17, 700, colors.ink, 1.2), css('hover')]} numberOfLines={1}>{team.team_name}</Text>
      <Text style={text(14, 400, colors.muted)} numberOfLines={1}>{seriesName(team)}</Text>
    </>
  );
}

interface ListProps {
  teams: Team[];
  /** The team that the page is about */
  current?: string;
  /** Instead of the weighted points and the change since last year */
  detail?: (team: Team) => string;
  testID?: string;
}

/** Teams under each other. The number on the shirt is the place in the table. */
export function TeamList({ teams, current, detail, testID }: ListProps) {
  return (
    <View role="list" testID={testID}>
      {teams.map((team, i) => {
        const isCurrent = team.team_id === current;
        const value = detail ? detail(team) : points(team.weighted_points);
        const label = [`${place(team.rank)}. ${team.team_name}`, seriesName(team), value, !detail && change(team)?.words];
        return (
          <View role="listitem" key={team.team_id}>
            <Press
              href={teamPath(team.team_id)}
              style={[styles.row, isCurrent && styles.current]}
              // In a browser the text in the link is read, and that is what somebody who speaks to the computer sees
              aria-label={isWeb ? undefined : label.filter(Boolean).join(', ')}
              {...(isCurrent && { 'aria-current': 'true' })}
              testID={testID && `${testID}-${i}`}
            >
              <Shirt of={team.shirt} size="row" label={spokenPlace(team)} style={styles.shirt} />
              <View style={styles.name}><TeamName team={team} /></View>
              {detail ? <Text style={text(15, 400, colors.muted)}>{value}</Text> : <Text style={heading(22)}>{value}</Text>}
              {!detail && <View style={styles.changeColumn}><Change team={team} /></View>}
            </Press>
          </View>
        );
      })}
    </View>
  );
}

/** Many shirts next to each other, like before a match */
export function LockerRoom<T extends TeamShirt>({ teams, detail, isWide, isShort, testID }: {
  teams: T[];
  /** Under the name */
  detail?: (team: T) => string;
  /** Fewer in each row on a computer, so that the text under the name has room */
  isWide?: boolean;
  /** Only the first two rows on a phone */
  isShort?: boolean;
  testID?: string;
}) {
  return (
    <View role="list" style={[styles.room, css(`room${isWide ? ' counties' : ''}${isShort ? ' short' : ''}`)]} testID={testID}>
      {(isShort && !isWeb ? teams.slice(0, 8) : teams).map((team, i) => (
        <View role="listitem" key={team.team_id} style={!isWeb && styles.locker}>
          <Press
            href={teamPath(team.team_id)}
            aria-label={isWeb ? undefined : `${place(team.rank)}. ${team.team_name}${detail ? `, ${detail(team)}` : ''}`}
            testID={testID && `${testID}-${i}`}
          >
            <Shirt of={team.shirt} size="small" label={spokenPlace(team)} />
            <Text style={[text(13, 650, colors.ink, 1.2), styles.lockerName, css('hover')]} numberOfLines={1}>{team.short_name}</Text>
            {detail && (
              <Text style={[text(13.5, 400, colors.onSurface, 1.25), styles.center]} numberOfLines={1}>{detail(team)}</Text>
            )}
          </Press>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 66,
    paddingVertical: 6,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  // Out to the sides, so that the text still is in line with the other teams
  current: {
    marginHorizontal: -10, paddingHorizontal: 10, borderRadius: 14, borderBottomColor: 'transparent', backgroundColor: colors.surface,
  },
  shirt: { width: 50 },
  name: { flex: 1, minWidth: 0 },
  change: { flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-end', gap: 4 },
  changeColumn: { width: 48 },
  // Out to the edges of the screen on a phone. The columns are in lib/style.ts, and in the apps there are four.
  room: {
    marginTop: 14,
    marginHorizontal: -PAGE_PADDING,
    paddingVertical: 22,
    paddingHorizontal: isWeb ? 12 : 8,
    backgroundColor: colors.surface,
    ...(!isWeb && { flexDirection: 'row', flexWrap: 'wrap', rowGap: 16 }),
  },
  locker: { width: '25%', paddingHorizontal: 3 },
  lockerName: { marginTop: 5, textAlign: 'center' },
  center: { textAlign: 'center' },
});
