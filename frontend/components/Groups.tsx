import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { SITE_URL } from '../lib/config';
import { errorStatus } from '../lib/errors';
import { place } from '../lib/format';
import { hasNumber, teamPath, type Derby, type Team } from '../lib/teams';
import { colors, css, onWhite, text } from '../lib/theme';
import { Meeting } from './Duel';
import { ErrorState, Loading, Missing } from './ErrorState';
import { Page } from './Page';
import { Button, Press } from './Press';
import { Shirt } from './Shirt';
import { spokenPlace } from './Teams';
import { Heading } from './Texts';
import { Wall, WallText } from './Wall';

// What the pages for a series, a county and a derby have in common

/** Until the answer is here, or instead of it */
export function NoGroup({ error, title, missing, about }: {
  error: unknown;
  /** "Serien" */
  title: string;
  /** What it says if there is no such page */
  missing: string;
  about: string;
}) {
  const isMissing = errorStatus(error) === 404;
  return (
    <Page title={title} description={`${title} i supermaratontabellen.`} isFull={isMissing} isHidden={isMissing}>
      {isMissing ? (
        <Missing title={missing} about={about} shirt="gone" isPage>
          <Button title="Till tabellen" href="/tabell" style={styles.button} testID="to-the-table" />
        </Missing>
      ) : error ? <ErrorState error={error} title={`${title} gick inte att hämta`} /> : <Loading title={`Hämtar ${title.toLowerCase()}.`} />}
    </Page>
  );
}

/** Where the page is on the site, in the words of schema.org. "above" is the page that leads here. */
export function whereItIs(above: Way, name: string) {
  return {
    '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: above[1], item: SITE_URL + above[0] },
      { '@type': 'ListItem', position: 2, name },
    ],
  };
}

/** What the page is about, next to the best team in front of its wall */
export function GroupTop({ children, team, label }: { children: React.ReactNode; team: Team; label: string }) {
  return (
    <View style={[styles.top, css('group-top')]}>
      <View>{children}</View>
      <Wall of={team} href={teamPath(team.team_id)} style={[styles.wall, css('group-wall')]} testID="best-team">
        <Shirt of={team.shirt} shadow isFirst label={spokenPlace(team)} style={[styles.shirt, css('group-shirt')]} />
        <WallText of={team}>
          <Text style={text(16, 650, team.wall_text)}>{hasNumber(team) ? label : 'Väntar på sin första match'}</Text>
          <Heading level={2} size={36} color={team.wall_text}>{team.team_name}</Heading>
        </WallText>
      </Wall>
    </View>
  );
}

/** Where the teams are among all of them, with one thin line for each place. The same is in the list of the teams. */
export function Places({ teams, total }: { teams: Team[]; total: number }) {
  const ranked = teams.filter(hasNumber).sort((one, other) => one.rank - other.rank);
  if (!ranked.length) return null;
  const at = new Map(ranked.map((team) => [team.rank, team]));
  const ends = ranked.length > 1 ? [ranked[0], ranked[ranked.length - 1]] : ranked;
  return (
    <View style={styles.places}>
      <Text style={text(15, 650)}>Platserna i supermaratontabellen</Text>
      <View style={styles.bars} aria-hidden>
        {Array.from({ length: total }, (_, i) => {
          const team = at.get(i + 1);
          return <View key={i} style={[styles.bar, team && [styles.tall, { backgroundColor: onWhite(team.wall) }]]} />;
        })}
      </View>
      <View style={styles.ends}>
        {ends.map((team) => <Text key={team.team_id} style={text(15, 400, colors.muted)}>{place(team.rank)} {team.short_name}</Text>)}
      </View>
    </View>
  );
}

export const kilometres = (distance: number) => (distance ? `${distance}\u00a0km` : 'Samma ort');

export function DerbyList({ derbies, detail }: { derbies: Derby[]; detail: (derby: Derby) => string }) {
  return (
    <View role="list" style={css('meetings')}>
      {derbies.map((derby) => (
        <View role="listitem" key={derby.slug}>
          <Meeting href={`/derby/${derby.slug}`} teams={derby.teams} detail={detail(derby)} />
        </View>
      ))}
    </View>
  );
}

/** An address and what it says */
export type Way = [string, string];

/** Ways to other pages of the same kind */
export function Ways({ ways, current }: { ways: Way[]; current?: string }) {
  return (
    <View style={styles.ways}>
      {ways.map(([href, title]) => {
        const isCurrent = href === current;
        return (
          <Press
            key={href}
            href={href}
            style={[styles.way, isCurrent ? styles.current : css('light-button')]}
            {...(isCurrent && { 'aria-current': 'page' as const })}
          >
            <Text style={text(15, 650, isCurrent ? colors.white : colors.ink)}>{title}</Text>
          </Press>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  button: { marginTop: 18 },
  top: { gap: 24 },
  wall: { height: 380, borderRadius: 24 },
  shirt: { position: 'absolute', left: '50%', top: 18, width: 290, transform: [{ translateX: '-50%' }] },
  places: { marginTop: 26, gap: 10 },
  bars: { flexDirection: 'row', alignItems: 'flex-end', height: 46, gap: 1 },
  bar: { flex: 1, height: 12, backgroundColor: '#cfd2d5' },
  tall: { flexGrow: 2.2, height: 46, borderRadius: 1, boxShadow: 'inset 0 0 0 0.5px rgba(20,22,26,.35)' },
  ends: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  ways: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 14 },
  way: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 17, borderRadius: 22, backgroundColor: colors.surface },
  current: { backgroundColor: colors.ink },
});
