import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { divisionInText, inWords, places, points, signed } from '../lib/format';
import type { Numbered, Team, TeamShirt } from '../lib/teams';
import { colors, css, heading, lightNumber, onWhite, text } from '../lib/theme';
import { Icon } from './Icon';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { spokenPlace } from './Teams';
import { Spoken } from './Texts';

// Two teams against each other, on the page for comparisons and on the page of a derby

type Side = 0 | 1;

/** Who is before the other, and what it would have taken */
export function Verdict({ one, other, year }: { one: Numbered; other: Numbered; year?: number }) {
  const [better, worse] = one.rank < other.rank ? [one, other] : [other, one];
  const missing = Math.floor((better.weighted_points - worse.weighted_points) / worse.multiplier) + 1;
  const isEqual = better.weighted_points === worse.weighted_points;
  return (
    <>
      <Text style={[text(21, 800, colors.ink, 1.25), styles.verdict, css('team-rank balance')]}>
        {better.team_name} {year ? 'var' : 'är'} {places(worse.rank - better.rank)} före {worse.team_name}{year && ` ${year}`}.
      </Text>
      <Text style={[text(16, 400, colors.muted, 1.45), styles.about]}>
        {isEqual
          ? 'Lagen har lika många viktade poäng.'
          : `Med ${inWords(missing)} poäng till i ${divisionInText(worse.division)} hade ${worse.short_name} gått om.`}
        {one.division !== other.division && ` Lagen ${year ? 'spelade' : 'spelar'} i olika serier, så poängen vägs med seriens vikt.`}
      </Text>
    </>
  );
}

interface Stat {
  title: string;
  value: (team: Team) => number;
  /** 1 if more is better, −1 if less is, and 0 if neither */
  best: 1 | 0 | -1;
  show?: (value: number) => string;
}

const perMatch = (team: Team, value: number) => (team.matches_played ? value / team.matches_played : 0);

const STATS: Stat[] = [
  { title: 'Viktade poäng', value: (team) => team.weighted_points, best: 1, show: points },
  { title: 'Poäng i serien', value: (team) => team.points, best: 1 },
  { title: 'Seriens vikt', value: (team) => team.multiplier, best: 1, show: points },
  { title: 'Vinster', value: (team) => team.wins, best: 1 },
  { title: 'Oavgjorda', value: (team) => team.draws, best: 0 },
  { title: 'Förluster', value: (team) => team.losses, best: -1 },
  { title: 'Gjorda mål', value: (team) => team.goals_for, best: 1 },
  { title: 'Insläppta mål', value: (team) => team.goals_against, best: -1 },
  { title: 'Målskillnad', value: (team) => team.goal_difference, best: 1, show: signed },
  { title: 'Andel vinster', value: (team) => Math.round(100 * perMatch(team, team.wins)), best: 1, show: (value) => `${value}\u00a0%` },
  { title: 'Mål per match', value: (team) => perMatch(team, team.goals_for), best: 1, show: (value) => value.toFixed(2).replace('.', ',') },
];

export function Numbers({ one, other }: { one: Team; other: Team }) {
  return (
    <View role="table" aria-label={`${one.team_name} jämfört med ${other.team_name}`} style={styles.numbers} testID="comparison-results">
      <View role="row" style={styles.spoken}>
        <Spoken><span role="columnheader">{one.team_name}</span><span role="columnheader">Vad</span><span role="columnheader">{other.team_name}</span></Spoken>
      </View>
      {STATS.map(({ title, value, best, show = String }) => {
        const values = [value(one), value(other)];
        const most = Math.max(...values, 0.001);
        const cell = (team: Team, i: Side) => (
          <View role="cell" style={styles.cell}>
            <Text
              style={[
                (values[i] - values[1 - i]) * best > 0 ? heading(27, colors.ink, 1) : lightNumber(27),
                i > 0 && styles.last,
                css('duel-value'),
              ]}
            >
              {show(values[i])}
            </Text>
          </View>
        );
        const bar = (team: Team, i: Side) => (
          <View
            style={[
              styles.bar,
              i ? styles.rightBar : styles.leftBar,
              { width: `${(50 * Math.max(0, values[i])) / most}%`, backgroundColor: onWhite(team.wall) },
              css('duel-bar'),
            ]}
          />
        );
        return (
          <View role="row" key={title} style={[styles.row, css('duel-row')]}>
            {cell(one, 0)}
            <Text role="rowheader" style={[text(15, 650), css('duel-name')]}>{title}</Text>
            {cell(other, 1)}
            {bar(one, 0)}
            {bar(other, 1)}
          </View>
        );
      })}
    </View>
  );
}

/** A line with two teams, and the way to the page about them */
export function Meeting({ href, teams, detail }: { href: string; teams: [TeamShirt, TeamShirt]; detail: string }) {
  return (
    <Press href={href} style={styles.meeting}>
      {teams.map((team) => <Shirt key={team.team_id} of={team.shirt} size="row" label={spokenPlace(team)} style={styles.small} />)}
      <View style={styles.meetingText}>
        <Text style={[text(16, 700, colors.ink, 1.25), css('hover')]}>{teams[0].short_name} mot {teams[1].short_name}</Text>
        <Text style={text(14, 400, colors.muted)}>{detail}</Text>
      </View>
      <Icon name="next" size={18} weight={2.6} />
    </Press>
  );
}

const styles = StyleSheet.create({
  verdict: { marginTop: 16 },
  about: { marginTop: 3 },
  numbers: { marginTop: 22 },
  spoken: { height: 0 },
  row: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 10,
    paddingTop: 14,
    paddingBottom: 29,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  cell: { flex: 1 },
  last: { textAlign: 'right' },
  bar: { position: 'absolute', bottom: 14, height: 8, minWidth: 3 },
  leftBar: { right: '50%', marginRight: 2, borderTopLeftRadius: 4, borderBottomLeftRadius: 4 },
  rightBar: { left: '50%', marginLeft: 2, borderTopRightRadius: 4, borderBottomRightRadius: 4 },
  meeting: {
    flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 68, borderBottomWidth: 1, borderBottomColor: colors.line,
  },
  small: { width: 50 },
  meetingText: { flex: 1, minWidth: 0 },
});
