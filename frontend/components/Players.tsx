import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { points } from '../lib/format';
import { teamPath, type Player } from '../lib/teams';
import { colors, css, heading, text } from '../lib/theme';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { spokenPlace } from './Teams';
import { Heading } from './Texts';
import { Wall } from './Wall';

const isWeb = Platform.OS === 'web';

interface Props {
  players: Player[];
  /** Instead of the team and the goals */
  detail?: (player: Player) => string;
  /** Instead of the weighted goals */
  value?: (player: Player) => string;
  testID: string;
}

/** Top scorers under each other. A player leads to the team. */
export function PlayerList({ players, detail, value, testID }: Props) {
  return (
    <View role="list">
      {players.map((player, i) => {
        const about = detail ? detail(player) : `${player.team_name}, ${player.goals} mål`;
        return (
          <View role="listitem" key={`${player.player_name} ${player.team_name}`}>
            <Press
              href={!detail && player.team_id ? teamPath(player.team_id) : undefined}
              disabled={!!detail || !player.team_id}
              style={styles.row}
              // In a browser the text in the link is read, and that is what somebody who speaks to the computer sees
              aria-label={isWeb ? undefined : `${player.rank}. ${player.player_name}, ${about}, ${points(player.weighted_goals)} viktade mål`}
              {...(!!detail && { role: 'none' })}
              testID={`${testID}-${i}`}
            >
              <Shirt of={player.shirt} size="row" label={spokenPlace(player)} style={styles.small} />
              <View style={styles.name}>
                <Text style={[text(17, 700, colors.ink, 1.2), css('hover')]} numberOfLines={1}>{player.player_name}</Text>
                <Text style={text(14, 400, colors.muted)} numberOfLines={1}>{about}</Text>
              </View>
              <Text style={heading(22)}>{value ? value(player) : points(player.weighted_goals)}</Text>
            </Press>
          </View>
        );
      })}
    </View>
  );
}

/** The best top scorers in front of the walls of their teams. The first one is the largest. */
export function Podium({ players, level = 3, testID }: { players: Player[]; level?: number; testID: string }) {
  return (
    <View style={[styles.podium, css('podium')]}>
      {players.map((player, i) => (
        <Press
          key={`${player.player_name} ${player.team_name}`}
          href={player.team_id ? teamPath(player.team_id) : undefined}
          disabled={!player.team_id}
          style={!isWeb && i > 0 && styles.half}
          testID={i ? `${testID}-${i}` : testID}
        >
          <Wall of={player} style={[styles.wall, !i && styles.firstWall, css('podium-wall')]}>
            <Shirt
              of={player.shirt}
              size="large"
              label={spokenPlace(player)}
              shadow
              style={[styles.shirt, i ? styles.other : styles.first, css('podium-shirt')]}
            />
          </Wall>
          <Heading level={level} size={i ? 24 : 40} style={[styles.title, css('podium-name hover-heading')]}>{player.player_name}</Heading>
          <Text style={[text(15, 400, colors.muted), styles.about, css('podium-text')]}>
            {player.team_name}{'\n'}
            <Text style={styles.strong}>{player.goals} mål</Text> gånger {points(player.multiplier)} är{' '}
            <Text style={styles.strong}>{points(player.weighted_goals)}</Text>
          </Text>
        </Press>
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
  small: { width: 50 },
  name: { flex: 1, minWidth: 0 },
  podium: { marginTop: 18, ...(!isWeb && { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 22 }) },
  half: { width: '48%' },
  wall: { height: 176, borderRadius: 18 },
  firstWall: { height: 318 },
  shirt: { position: 'absolute', left: '50%', transform: [{ translateX: '-50%' }] },
  first: { width: 330, top: 16 },
  other: { width: 172, top: 14 },
  title: { marginTop: 12 },
  about: { marginTop: 5 },
  strong: { color: colors.ink, fontWeight: '700' },
});
