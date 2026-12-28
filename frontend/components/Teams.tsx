import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { divisionName, points, signed } from '../lib/format';
import { teamPath, type Team } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Press } from './Press';
import { MiniScarf } from './Scarf';

/** How many places a team has climbed or dropped in a year */
export function Change({ team }: { team: Team }) {
  const change = team.last_rank && team.last_rank - team.rank;
  const color = change ? (change > 0 ? colors.up : colors.down) : colors.muted;
  return (
    <Text style={[text(15, 500, color), styles.number, styles.change]}>
      {change === null ? (team.is_new ? 'ny' : '') : signed(change)}
    </Text>
  );
}

interface Props {
  teams: Team[];
  /** For the links, if it is not the latest season */
  season?: number;
  /** The team that the page is about */
  current?: string;
  /** Everything on one line when the window is wide */
  spread?: boolean;
  /** Choose a team instead of opening its page */
  onPick?: (team: Team) => void;
  testID?: string;
}

/** Teams under each other: place, scarf, name, change and weighted points */
export function TeamList({ teams, season, current, spread, onPick, testID }: Props) {
  return (
    <View role="list" testID={testID}>
      {teams.map((team, i) => (
        <View role="listitem" key={team.team_id}>
          <Press
            href={onPick ? undefined : teamPath(team.team_id, season)}
            onPress={onPick && (() => onPick(team))}
            style={[styles.row, i > 0 && styles.line, team.team_id === current && styles.current]}
            // In a browser the text in the link is read, and that is what somebody who speaks to the computer sees
            aria-label={Platform.OS === 'web' ? undefined : `${team.rank}. ${team.team_name}, ${divisionName(team.division)}, ${points(team.weighted_points)} viktade poäng`}
            testID={testID && `${testID}-${i}`}
          >
            <Text style={[text(15, 400, colors.muted), styles.rank]}>{team.rank}</Text>
            <MiniScarf wool={team.colors} />
            <View style={[styles.name, spread && css('spread')]}>
              <Text style={text(16, 600, colors.ink, 1.25)} numberOfLines={1}>{team.team_name}</Text>
              <Text style={text(13, 400, colors.muted, 1.25)} numberOfLines={1}>{divisionName(team.division)}</Text>
            </View>
            <Change team={team} />
            <Text style={[text(16, 700), styles.number, styles.points]}>{points(team.weighted_points)}</Text>
          </Press>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 54, paddingVertical: 4 },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
  // Out to the sides, so that the text still is in line with the other teams
  current: { backgroundColor: colors.surface, marginHorizontal: -10, paddingHorizontal: 10, borderRadius: 10 },
  rank: { width: 26 },
  name: { flex: 1, minWidth: 0 },
  number: { textAlign: 'right', fontVariant: ['tabular-nums'] },
  change: { minWidth: 36 },
  points: { width: 52 },
});
