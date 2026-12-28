import { router, useLocalSearchParams, type Href } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Icon } from '../../components/Icon';
import { Later } from '../../components/Later';
import { Columns } from '../../components/Layout';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { Button, Press, TextLink } from '../../components/Press';
import { TeamScarf } from '../../components/Scarf';
import { TeamList } from '../../components/Teams';
import { Card, Intro, SectionTitle, Title } from '../../components/Texts';
import { address, useApi } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { SITE_URL } from '../../lib/config';
import { errorMessage, errorStatus } from '../../lib/errors';
import { divisionName, inWords, newsOfTheYear, number, place, points, seriesName, signed } from '../../lib/format';
import { goBack } from '../../lib/navigation';
import { useSeason } from '../../lib/seasons';
import { share } from '../../lib/share';
import { teamPath, type Player, type Team } from '../../lib/teams';
import { bleed, colors, css, text } from '../../lib/theme';

interface TeamPage {
  season: number;
  team: Team;
  /** The number of teams in the ranking */
  total: number;
  neighbours: Team[];
  /** The best teams in the same part of Sweden, and this one */
  county: { teams: Team[]; total: number; rank: number } | null;
  /** How many teams in a higher division that are behind this one */
  ahead_of: { division: string; teams: number } | null;
  history: (Pick<Team, 'rank' | 'division' | 'league_group' | 'weighted_points'> & { season: number; total: number })[];
  scorers: Player[];
}

/** One page for each team when the site is built. The others, like new teams, use the page for "[slug]". */
export async function generateStaticParams(): Promise<{ slug: string }[]> {
  if (process.env.EXPO_OS !== 'web') return [];
  // With import() it is not a part of what visitors download
  const { default: pages } = await import('../../data/pages.json');
  return Object.keys(pages).filter((path) => path.startsWith('/teams/')).map((path) => ({ slug: path.split('/')[2] }));
}

/** "Division 2 Norra Svealand. Upp 81 platser på ett år, och före fem lag i Allsvenskan." */
function summary({ team, ahead_of: ahead }: TeamPage): string {
  const news = newsOfTheYear(team);
  const before = ahead && `före ${inWords(ahead.teams)} lag i ${divisionName(ahead.division)}`;
  const sentence = news && before ? `${news}, och ${before}` : news || (before && `F${before.slice(1)}`);
  return [seriesName(team), sentence].filter(Boolean).join('. ') + '.';
}

export default function TeamScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { chosen, latest } = useSeason();
  const { data, error } = useApi<TeamPage>(`/teams/${encodeURIComponent(slug)}`, { season: chosen });
  const teamId = data?.team.team_id;

  // Links from before have other names in them. The server knows which team it is.
  useEffect(() => {
    if (teamId && teamId !== slug) router.replace(teamPath(teamId, chosen) as Href);
  }, [teamId, slug, chosen]);

  if (!data) {
    const isMissing = errorStatus(error) === 404;
    return (
      <Page title="Laget" description="Ett lag i supermaratontabellen." isHidden>
        {isMissing ? (
          <View style={styles.top}>
            <Title>Laget finns inte{chosen ? ` i tabellen ${chosen}` : ''}</Title>
            <Intro>Det kan spela i en serie som vi inte har med än, eller ha bytt namn.</Intro>
            {chosen && <TextLink title="Visa lagets senaste säsong" href={teamPath(slug)} />}
            <TextLink title="Till tabellen" href="/tabell" />
          </View>
        ) : error ? <ErrorState error={error} /> : <Loading />}
      </Page>
    );
  }

  const { team, season, total, neighbours, county, history, scorers } = data;
  const isLatest = season === latest;
  const headline = team.matches_played
    ? `${team.team_name} ${isLatest ? 'är' : 'var'} ${place(team.rank)} i Sverige${isLatest ? '' : ` ${season}`}`
    : `${team.team_name} ${season}`;

  return (
    <Page
      title={headline}
      description={`${team.team_name} i ${seriesName(team)}: plats ${team.rank} av ${total} i supermaratontabellen ${season}, med ${team.points} poäng och ${signed(team.goal_difference)} i målskillnad.`}
      image={`/api/share/${team.team_id}.png`}
      facts={{
        '@graph': [
          {
            '@type': 'SportsTeam',
            name: team.team_name,
            sport: 'Fotboll',
            ...(team.county && { location: { '@type': 'AdministrativeArea', name: team.county } }),
            memberOf: { '@type': 'SportsOrganization', name: seriesName(team) },
          },
          {
            '@type': 'BreadcrumbList',
            itemListElement: [
              { '@type': 'ListItem', position: 1, name: 'Supermaratontabellen', item: `${SITE_URL}/tabell` },
              { '@type': 'ListItem', position: 2, name: team.team_name },
            ],
          },
        ],
      }}
    >
      <Columns style={css('team')}>
        <View style={[bleed, css('scarf')]}>
          <TeamScarf wool={team.colors} place={team.rank} name={team.team_name} length={430} />
          {Platform.OS === 'web' && (
            <View style={[styles.over, css('narrow over')]}>
              <Press style={styles.back} onPress={goBack} aria-label="Tillbaka" testID="team-back-btn">
                <Icon name="back" />
              </Press>
              <Press style={styles.home} href="/" aria-label="Fotbollsliv, till startsidan">
                <Text style={[text(17, 700), styles.logo]}>fotbollsliv</Text>
              </Press>
            </View>
          )}
        </View>

        <View style={styles.content}>
          <View style={styles.top}>
            <Title style={css('team-title')}>{headline}</Title>
            <Intro>{summary(data)}</Intro>
            <Actions team={team} headline={headline} season={isLatest ? undefined : season} />
          </View>

          <Card>
            <SectionTitle>Så räknas platsen</SectionTitle>
            <View style={styles.sum}>
              <Figure title="poäng">{team.points}</Figure>
              <Text style={text(26, 600, colors.muted)}>×</Text>
              <Figure title={divisionName(team.division).toLowerCase()}>{number(team.multiplier)}</Figure>
              <Text style={text(26, 600, colors.muted)}>=</Text>
              <Figure title="viktade poäng" testID="weighted-points">{points(team.weighted_points)}</Figure>
            </View>
          </Card>

          <Later style={styles.content}>
            <View>
              <SectionTitle>Närmast i tabellen</SectionTitle>
              <TeamList teams={neighbours} season={chosen} current={team.team_id} testID="neighbour" />
            </View>

            {county && county.total > 1 && (
              <View>
                <SectionTitle note={`${place(county.rank)} av ${county.total} lag`}>Bäst i {team.county}</SectionTitle>
                <TeamList teams={county.teams} season={chosen} current={team.team_id} testID="county" />
              </View>
            )}

            {!!team.matches_played && <Season team={team} season={season} />}

            {!!scorers.length && (
              <View>
                <SectionTitle note="viktade mål">Målskyttar</SectionTitle>
                <PlayerList players={scorers} season={chosen} withGoals testID="team-scorer" />
              </View>
            )}

            {history.length > 1 && (
              <View>
                <SectionTitle>År för år</SectionTitle>
                {history.map((year) => (
                  <Press
                    key={year.season}
                    href={teamPath(team.team_id, year.season === latest ? undefined : year.season)}
                    style={[styles.year, year.season === season && styles.thisYear]}
                    {...{ 'aria-current': year.season === season ? 'true' : undefined }}
                    testID={`year-${year.season}`}
                  >
                    <Text style={text(16, 600)}>{year.season}</Text>
                    <Text style={[text(15, 400, colors.muted), styles.series]} numberOfLines={1}>{seriesName(year)}</Text>
                    <Text style={text(16, 600)}>{place(year.rank)} av {year.total}</Text>
                  </Press>
                ))}
              </View>
            )}
          </Later>
        </View>
      </Columns>
    </Page>
  );
}

function Actions({ team, headline, season }: { team: Team; headline: string; season?: number }) {
  const { followed, follow } = useAuth();
  const [message, setMessage] = useState<string>();
  const [isWaiting, setIsWaiting] = useState(false);
  const isFollowed = followed.includes(team.team_id);

  const toggle = async () => {
    setIsWaiting(true);
    try {
      await follow(team.team_id, !isFollowed);
      setMessage(isFollowed ? 'Du följer inte laget längre.' : 'Laget ligger nu under Mitt lag.');
    } catch (error) {
      setMessage(errorMessage(error));
    }
    setIsWaiting(false);
  };

  return (
    <View style={styles.actions}>
      <View style={styles.buttons}>
        <Button
          title={isFollowed ? 'Följer' : 'Följ laget'}
          filled={!isFollowed}
          onPress={toggle}
          disabled={isWaiting}
          style={styles.action}
          isOn={isFollowed}
          testID="follow-team-btn"
        />
        <Button
          title="Jämför"
          href={address('/jamfor', { lag1: team.team_id, season })}
          style={styles.action}
          testID="team-compare-btn"
        />
        <Button
          title="Dela"
          onPress={async () => setMessage(await share(headline, teamPath(team.team_id, season)))}
          style={styles.action}
          testID="share-btn"
        />
      </View>
      <Text style={text(15, 400, colors.muted)} aria-live="polite" testID="team-message">{message}</Text>
    </View>
  );
}

function Figure({ title, children, testID }: { title: string; children: React.ReactNode; testID?: string }) {
  return (
    <View>
      <Text style={text(28, 700, colors.ink, 1.15)} testID={testID}>{children}</Text>
      <Text style={text(14, 400, colors.muted)}>{title}</Text>
    </View>
  );
}

/** How the matches went */
function Season({ team, season }: { team: Team; season: number }) {
  const results = [
    { title: 'vinster', count: team.wins, color: colors.up },
    { title: 'oavgjorda', count: team.draws, color: colors.edge },
    { title: 'förluster', count: team.losses, color: colors.down },
  ];
  const perMatch = (n: number) => number(Math.round((100 * n) / team.matches_played) / 100);
  const facts: [string, string][] = [
    ['Matcher', `${team.matches_played}`],
    ['Andel vinster', `${Math.round((100 * team.wins) / team.matches_played)} %`],
    ['Mål', `${team.goals_for}–${team.goals_against} (${signed(team.goal_difference)})`],
    ['Mål per match', perMatch(team.goals_for)],
    ['Poäng per match', perMatch(team.points)],
    ['Viktade poäng per match', perMatch(team.weighted_points)],
  ];
  return (
    <View>
      <SectionTitle>Säsongen {season}</SectionTitle>
      <View style={styles.bar}>
        {results.map(({ title, count, color }) => !!count && (
          <View key={title} style={{ flex: count, backgroundColor: color }} />
        ))}
      </View>
      <View style={styles.results}>
        {results.map(({ title, count, color }) => (
          <View key={title} style={styles.result}>
            <View style={[styles.dot, { backgroundColor: color }]} />
            <Text style={text(15)}>{count} {title}</Text>
          </View>
        ))}
      </View>
      {facts.map(([title, value]) => (
        <View key={title} style={styles.fact}>
          <Text style={text(15, 400, colors.muted)}>{title}</Text>
          <Text style={text(16, 600)}>{value}</Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  over: { position: 'absolute', left: 12, right: 12, flexDirection: 'row', justifyContent: 'space-between' },
  back: {
    width: 44, height: 44, borderRadius: 22, backgroundColor: colors.white, alignItems: 'center', justifyContent: 'center',
  },
  home: { height: 44, borderRadius: 22, paddingHorizontal: 18, backgroundColor: colors.white, justifyContent: 'center' },
  logo: { letterSpacing: -0.7 },
  content: { gap: 32 },
  top: { gap: 8 },
  actions: { gap: 8, marginTop: 10 },
  buttons: { flexDirection: 'row', gap: 8 },
  action: { flex: 1, paddingHorizontal: 6 },
  sum: { flexDirection: 'row', justifyContent: 'space-between', maxWidth: 420 },
  year: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    minHeight: 48,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  thisYear: { backgroundColor: colors.surface, marginHorizontal: -10, paddingHorizontal: 10, borderRadius: 10 },
  series: { flex: 1 },
  bar: { flexDirection: 'row', gap: 2, height: 12, borderRadius: 6, overflow: 'hidden', marginTop: 4 },
  results: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 18, marginVertical: 10 },
  result: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  dot: { width: 10, height: 10, borderRadius: 5 },
  fact: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    minHeight: 40,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
});
