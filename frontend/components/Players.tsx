import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { points } from '../lib/format';
import { teamPath, type Player } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Press } from './Press';
import { MiniScarf } from './Scarf';

interface Props {
  players: Player[];
  /** For the links, if it is not the latest season */
  season?: number;
  /** Also the place and the real number of goals. Without it there is only what counts: the weighted goals. */
  withGoals?: boolean;
  /** Two next to each other when the window is wide */
  isLong?: boolean;
  testID: string;
}

/** Top scorers under each other. A player leads to the team. */
export function PlayerList({ players, season, withGoals, isLong, testID }: Props) {
  return (
    <View role="list" style={isLong && css('halves')}>
      {players.map((player, i) => (
        <View role="listitem" key={`${player.player_name} ${player.team_name}`}>
          <Press
            href={player.team_id ? teamPath(player.team_id, season) : undefined}
            disabled={!player.team_id}
            style={[styles.row, (isLong || i > 0) && styles.line]}
            // In a browser the text in the link is read, and that is what somebody who speaks to the computer sees
            aria-label={Platform.OS === 'web' ? undefined : `${player.rank}. ${player.player_name}, ${player.team_name}, ${player.goals} mål, ${points(player.weighted_goals)} viktade mål`}
            testID={`${testID}-${i}`}
          >
            {withGoals && <Text style={[text(15, 400, colors.muted), styles.rank]}>{player.rank}</Text>}
            <MiniScarf wool={player.colors} />
            <View style={styles.name}>
              <Text style={text(16, 600, colors.ink, 1.25)} numberOfLines={1}>{player.player_name}</Text>
              <Text style={text(13, 400, colors.muted, 1.25)} numberOfLines={1}>
                {player.team_name}
                {withGoals && !!player.matches && `, ${points(player.goals / player.matches)} mål per match`}
              </Text>
            </View>
            {withGoals && <Text style={[text(15, 400, colors.muted), styles.number]}>{player.goals} mål</Text>}
            <Text style={[text(16, 700), styles.number, styles.points]}>{points(player.weighted_goals)}</Text>
          </Press>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 54, paddingVertical: 4 },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
  rank: { width: 26 },
  name: { flex: 1, minWidth: 0 },
  number: { textAlign: 'right', fontVariant: ['tabular-nums'] },
  points: { width: 46 },
});
