import { router, useLocalSearchParams, type Href } from 'expo-router';
import React, { useEffect } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { Numbers, Verdict } from '../../components/Duel';
import { DerbyList, kilometres, NoGroup, Ways, whereItIs, type Way } from '../../components/Groups';
import { Later } from '../../components/Later';
import { Inner, Part } from '../../components/Layout';
import { notify } from '../../components/Notice';
import { Page } from '../../components/Page';
import { Button, Press } from '../../components/Press';
import { Shirt } from '../../components/Shirt';
import { spokenPlace } from '../../components/Teams';
import { Heading, SectionTitle } from '../../components/Texts';
import { Wall } from '../../components/Wall';
import { useApi } from '../../lib/api';
import { countyName, number, place, seriesInText } from '../../lib/format';
import { share } from '../../lib/share';
import { comparePath, hasNumber, teamPath, type Derby, type Team } from '../../lib/teams';
import { colors, css, heading, lightNumber, text, vw } from '../../lib/theme';

interface DerbyPage extends Omit<Derby, 'teams' | 'series'> {
  teams: [Team, Team];
  season: number;
  is_over: boolean;
  /** How many teams that have a number, in all of the series */
  total: number;
  /** Where the two were in each season, in the same order as the teams. Null if it was not in the table. */
  history: { season: number; ranks: [number | null, number | null] }[];
  series: { name: string; slug: string };
  counties: { county: string; slug: string }[];
  /** More derbies for the two */
  others: Derby[];
}

/** They are not in the same series any more, so there is only the page where any two teams can be compared */
type NoDerby = { compare: [string, string] };

export async function generateStaticParams(): Promise<{ slug: string }[]> {
  if (process.env.EXPO_OS !== 'web') return [];
  const { default: pages } = await import('../../data/pages.json');
  return Object.keys(pages).filter((path) => path.startsWith('/derbies/')).map((path) => ({ slug: path.split('/')[2] }));
}

export default function DerbyScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { data: answer, error } = useApi<DerbyPage | NoDerby>(`/derbies/${encodeURIComponent(slug)}`);
  const data = answer && !('compare' in answer) ? answer : undefined;
  const elsewhere = answer && 'compare' in answer ? comparePath(...answer.compare)
    : data && data.slug !== slug ? `/derby/${data.slug}` : undefined;
  useEffect(() => {
    if (elsewhere) router.replace(elsewhere as Href);
  }, [elsewhere]);

  if (!data) {
    return (
      <NoGroup
        error={error}
        title="Derbyt"
        missing="Derbyt finns inte"
        about="Ett derby får en egen sida när lagen spelar i samma serie och har högst 15 km mellan sig."
      />
    );
  }

  const { teams, distance, season, is_over: isOver, total, history, series, counties, others } = data;
  const [one, other] = teams;
  const title = `${one.short_name} mot ${other.short_name}`;
  const path = `/derby/${data.slug}`;
  const isReady = hasNumber(one) && hasNumber(other);
  const places = isReady ? `${one.team_name} är nummer ${one.rank} och ${other.team_name} nummer ${other.rank}` : '';
  return (
    <Page
      title={`${title}: så står derbyt ${season}`}
      description={isReady
        ? `${places} bland ${number(total)} svenska herrlag. Jämför lagen i derbyt siffra för siffra.`
        : `${one.team_name} och ${other.team_name} spelar i ${seriesInText(series.name)} ${season}. Jämför lagen i derbyt.`}
      image={`/api/share/derby/${data.slug}.jpg`}
      address={path}
      facts={whereItIs(['/derbyn', 'Derbyna'], title)}
      isFull
    >
      <View role="region" aria-label="Lagen" style={[styles.versus, css('versus')]}>
        {teams.map((team, i) => (
          <Wall key={team.team_id} of={team} isTop={i ? 'right' : 'left'} style={styles.wall}>
            <Shirt of={team.shirt} shadow isFirst label={spokenPlace(team)} style={[styles.shirt, css('versus-shirt')]} />
            <View style={[styles.link, css('versus-button')]}>
              <Press href={teamPath(team.team_id)} style={[styles.button, css('white-button')]} testID={`derby-team-${i + 1}`}>
                <Text style={[text(15, 700, colors.ink, 1.2), css('versus-name')]} numberOfLines={1}>{team.short_name}</Text>
              </Press>
            </View>
          </Wall>
        ))}
      </View>

      <Inner style={[styles.duel, css('duel')]}>
        <Heading level={1} size={vw(11, 44)} style={css('duel-title')}>{title}</Heading>
        <Text style={[text(17, 400, colors.muted, 1.5), styles.about]}>
          Derby i {seriesInText(series.name)}. {distance ? `${kilometres(distance)} mellan lagen.` : 'Båda lagen kommer från samma ort.'}
        </Text>
        {isReady ? (
          <>
            <Verdict one={one} other={other} />
            <Button
              title="Dela derbyt"
              icon="share"
              onPress={async () => notify(await share(`${title}: ${places} bland ${number(total)} lag.`, path))}
              style={[styles.share, css('duel-share')]}
              testID="share-btn"
            />
          </>
        ) : (
          <Text style={[text(21, 800, colors.ink, 1.25), styles.wait, css('team-rank balance')]}>
            Lagen går att jämföra när båda har spelat sin första match.
          </Text>
        )}

        <Later>
          {!!history.length && (
            <Part>
              <SectionTitle about={`Lagens platser bland alla lag${isOver ? ' när säsongen var slut' : ''}.`}>
                {isOver ? 'Vem slutade före?' : 'Vem är före?'}
              </SectionTitle>
              <View role="list">
                {history.map(({ season: year, ranks }) => (
                  <Year key={year} season={year} isNow={year === season && !isOver} teams={teams} ranks={ranks} />
                ))}
              </View>
            </Part>
          )}
          {isReady && (
            <Part>
              <SectionTitle>Siffra för siffra</SectionTitle>
              <Numbers one={one} other={other} />
            </Part>
          )}
          {!!others.length && (
            <Part>
              <SectionTitle link={{ title: 'Alla derbyn', href: '/derbyn' }}>Fler derbyn för lagen</SectionTitle>
              <DerbyList
                derbies={others}
                detail={(derby) => `${derby.series}, ${kilometres(derby.distance).toLowerCase()}`}
              />
            </Part>
          )}
          <Part>
            <SectionTitle>Läs vidare</SectionTitle>
            <Ways ways={[
              [`/serie/${series.slug}`, series.name],
              ...counties.map((each): Way => [`/lan/${each.slug}`, `Lagen i ${countyName(each.county)}`]),
              ...(others.length ? [] : [['/derbyn', 'Alla derbyn'] as Way]),
            ]}
            />
          </Part>
        </Later>
      </Inner>
    </Page>
  );
}

/** The places of the two in one season, with the better one in bold */
function Year({ season, isNow, teams, ranks }: {
  season: number; isNow: boolean; teams: [Team, Team]; ranks: [number | null, number | null];
}) {
  const side = (i: 0 | 1) => {
    const [rank, other] = [ranks[i], ranks[1 - i]];
    const words = rank !== null ? place(rank) : isNow ? 'Inget nummer än' : 'Inte med';
    const look = rank === null ? text(16, 400, colors.muted)
      : other === null || rank < other ? heading(34, colors.ink, 1) : lightNumber(34);
    return (
      <Text style={[look, styles.side, i === 1 && styles.last]} aria-label={`${teams[i].short_name}: ${words}`} role="img">
        {words}
      </Text>
    );
  };
  return (
    <View role="listitem" style={styles.year}>
      {side(0)}
      <Text style={text(16, 650)}>{season}{isNow && ', just nu'}</Text>
      {side(1)}
    </View>
  );
}

const styles = StyleSheet.create({
  versus: { height: vw(104, 440), ...(Platform.OS !== 'web' && { flexDirection: 'row' }) },
  wall: { flex: 1 },
  shirt: { position: 'absolute', left: '50%', top: 72, width: vw(57, 250), transform: [{ translateX: '-50%' }] },
  link: { position: 'absolute', left: 10, right: 10, bottom: 12 },
  button: {
    minHeight: 46, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, borderRadius: 23,
    backgroundColor: colors.white,
  },
  duel: { paddingTop: 24 },
  about: { marginTop: 10 },
  wait: { marginTop: 16 },
  share: { marginTop: 18 },
  year: {
    flexDirection: 'row', alignItems: 'baseline', gap: 10, paddingVertical: 16, borderBottomWidth: 1, borderBottomColor: colors.line,
  },
  side: { flex: 1 },
  last: { textAlign: 'right' },
});
