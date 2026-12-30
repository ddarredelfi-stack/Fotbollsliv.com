import React, { useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { Ads, PostCard, useAds, type BlogAnswer } from '../../components/Blog';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Columns, Inner, Part, Wide } from '../../components/Layout';
import { NewsList, NewsPlaceholder, topAndRest, TopNews, type NewsAnswer } from '../../components/News';
import { Page } from '../../components/Page';
import { PlayerList, Podium } from '../../components/Players';
import { Button, ButtonLook, Press } from '../../components/Press';
import { Rail } from '../../components/Rail';
import { SeasonNote } from '../../components/SeasonNote';
import { Shirt } from '../../components/Shirt';
import { hasChanges, LockerRoom, spokenPlace, TeamList } from '../../components/Teams';
import { Heading, SectionTitle } from '../../components/Texts';
import { DARK_WALL, Wall, WallText } from '../../components/Wall';
import { useApi } from '../../lib/api';
import { aboutTheArrow, capital, countyName, divisionInText, number, places, seriesName, signed } from '../../lib/format';
import {
  comparePath, hasNumber, teamPath, type Numbered, type Player, type TableAnswer, type Team, type TeamShirt,
} from '../../lib/teams';
import { colors, css, heading, text } from '../../lib/theme';

interface Stats {
  season: number;
  is_over: boolean;
  total_teams: number;
  total_goals: number;
  total_matches: number;
  division_names: string[];
  most_goals_team: Team | null;
  best_defense_team: Team | null;
  best_goal_diff_team: Team | null;
  /** Null until the teams have played more than a few matches. Before that there is not much to say about the season. */
  best_win_pct_team: Team | null;
  /** The three that have climbed the most since last year */
  climbers: Team[];
  /** Two good teams from the same town, or none */
  derby: Numbered[];
  county_winners: (TeamShirt & { county: string })[];
  /** Some of the teams that have not played yet */
  waiting: TeamShirt[];
  weekly_team: Team | null;
}

const ROWS = 5; // Of the table, on a phone. A computer has room for the double.

export default function HomeScreen() {
  const { data: table, error } = useApi<TableAnswer>('/marathon-table', { per_page: 2 * ROWS });
  const { data: stats } = useApi<Stats>('/stats');
  const players = useApi<{ players: Player[] }>('/top-scorers', { limit: 7 }).data?.players;

  const { season = 0, total = 0, waiting = 0, is_over: isOver } = table ?? {};
  const teams = table?.entries.filter(hasNumber) ?? [];
  const all = number(total + waiting);
  const series = `från Allsvenskan till ${divisionInText(stats?.division_names.at(-1) ?? 'Division 2')}`;

  return (
    <Page
      title="Fotbollsliv – alla svenska herrlag i en gemensam tabell"
      description={`Vilket nummer har ditt lag? ${all} svenska herrlag, ${series}, i en gemensam tabell. Sök upp ditt lag och se vilken plats det har i Sverige.`}
      facts={{ '@type': 'WebSite', name: 'Fotbollsliv', inLanguage: 'sv' }}
      isFull
      isTab
    >
      {!table || !teams.length ? (
        error ? <ErrorState error={error} title="Tabellen gick inte att hämta" /> : <Inner><Loading title="Hämtar tabellen." /></Inner>
      ) : (
        <>
          <Rail
            teams={teams}
            total={total}
            title="Vilket nummer har ditt lag?"
            about={waiting ? `Numret på ryggen är lagets plats bland de ${number(total)} lag som har börjat säsongen ${season}.`
              : isOver ? `Numret på ryggen är lagets slutliga plats ${season}, bland ${all} herrlag ${series}.`
              : `Numret på ryggen är lagets plats i tabellen över ${all} herrlag, ${series}.`}
          />

          <Later>
            <Inner>
              <SeasonNote table={table} waiting={stats?.waiting ?? []} />
              <Columns>
                <Part>
                  <SectionTitle>{isOver ? 'Slutställning' : 'Tabellen'} {season}</SectionTitle>
                  <Text style={[text(16, 400, colors.muted), styles.about]}>
                    Numret på ryggen är lagets {isOver ? 'slutliga plats' : waiting ? 'plats bland dem som har börjat' : 'plats'}.
                    {hasChanges(teams) && ` ${aboutTheArrow(table)}`}
                  </Text>
                  <TeamList teams={teams.slice(0, ROWS)} testID="top-team" />
                  <Wide><TeamList teams={teams.slice(ROWS)} testID="next-team" /></Wide>
                  <Button title={`Visa alla ${all} lag`} href="/tabell" style={styles.more} testID="see-table-btn" />
                </Part>
                <Part>
                  <SectionTitle link={{ title: 'Fler nyheter', href: '/nyheter' }}>Nyheter</SectionTitle>
                  <LatestNews />
                </Part>
              </Columns>

              {!!stats?.climbers.length && <Rockets teams={stats.climbers} />}

              {!!players?.length && (
                <Part>
                  <SectionTitle
                    link={{ title: 'Hela skytteligan', href: '/skytteliga' }}
                    about="Målen gånger seriens vikt. Numret är spelarens plats i skytteligan."
                  >
                    Skytteligan
                  </SectionTitle>
                  <View style={css('leader')}>
                    <Podium players={players.slice(0, 1)} testID="home-leader" />
                    <PlayerList players={players.slice(1)} testID="home-scorer" />
                  </View>
                </Part>
              )}
            </Inner>

            {stats?.best_win_pct_team && <Records stats={stats} />}

            <Inner>
              {stats && <TwoWalls weekly={stats.weekly_team} derby={stats.derby} />}
              {!!stats?.county_winners.length && <Counties teams={stats.county_winners} />}
              <BlogAndAds />
            </Inner>
          </Later>
        </>
      )}
    </Page>
  );
}

function LatestNews() {
  const { data, error } = useApi<NewsAnswer>('/news');
  if (!data) return error ? <NoNews /> : <NewsPlaceholder rows={3} />;
  const [top, rest] = topAndRest(data.items);
  if (!top) return <NoNews />;
  return (
    <>
      <View style={styles.top}><TopNews item={top} teams={data.teams} level={3} testID="home-top-news" /></View>
      <NewsList items={rest.slice(0, 3)} teams={data.teams} testID="home-news" />
    </>
  );
}

const NoNews = () => <Text style={[text(16, 400, colors.muted), styles.empty]}>Inga nyheter just nu.</Text>;

/** The teams that have climbed the most since last year. The arrows in the table can be about the last week. */
function Rockets({ teams }: { teams: Team[] }) {
  return (
    <Part>
      <SectionTitle>Årets raketer</SectionTitle>
      <View style={[styles.rockets, css('rockets')]}>
        {teams.map((team, i) => (
          <Wall key={team.team_id} of={team} href={teamPath(team.team_id)} style={[styles.rocket, css('rocket')]} testID={`climber-${i}`}>
            <Shirt of={team.shirt} shadow label={spokenPlace(team)} style={[styles.rocketShirt, css('rocket-shirt')]} />
            <View style={[styles.rocketText, css('rocket-text')]}>
              <Text style={[heading(52, team.wall_text, 0.85), css('rocket-number')]}>+{team.climbed}</Text>
              <Text style={[text(17, 700, team.wall_text, 1.2), styles.rocketName, css('rocket-name')]}>{team.team_name}</Text>
              <Text style={text(14, 500, team.wall_text)}>Från {team.last_year} till {team.rank}</Text>
            </View>
          </Wall>
        ))}
      </View>
    </Part>
  );
}

function Records({ stats }: { stats: Stats }) {
  const { season } = stats;
  const records: [Team | null, (team: Team) => string, string][] = [
    [stats.most_goals_team, (team) => `${team.goals_for}`, 'gjorda mål, flest av alla lag'],
    [stats.best_defense_team, (team) => `${team.goals_against}`, 'insläppta mål, minst av alla lag'],
    [stats.best_goal_diff_team, (team) => signed(team.goal_difference), 'i målskillnad, bäst av alla lag'],
    [
      stats.best_win_pct_team, (team) => `${Math.round((100 * team.wins) / team.matches_played)}\u00a0%`,
      'av matcherna vunna, högst andel av alla',
    ],
  ];
  const total = `${number(stats.total_teams)} lag`;
  const matches = `${number(stats.total_matches)} matcher säsongen ${season}`;
  const goals = `${number(stats.total_goals)} mål`;
  return (
    <View style={[styles.black, css('black on-dark')]}>
      <Inner>
        <Heading level={2} size={33} color={colors.white} style={css('section-title')}>Bäst {season}</Heading>
        <View role="list" style={[styles.records, css('records')]}>
          {records.map(([team, value, about]) => team && (
            <View role="listitem" key={about} style={Platform.OS !== 'web' && styles.half}>
              <Text style={[heading(76, colors.white, 0.82), css('record')]}>{value(team)}</Text>
              <Text style={[text(15, 400, colors.onInk), styles.recordText, css('record-text balance')]}>{about}</Text>
              <Press href={teamPath(team.team_id)} style={[styles.recordTeam, css('record-team')]}>
                <Shirt of={team.shirt} size="row" label={spokenPlace(team)} style={[styles.recordShirt, css('record-shirt')]} />
                <Text style={[text(16, 700, colors.white, 1.2), styles.recordName, css('record-name hover')]}>{team.team_name}</Text>
              </Press>
            </View>
          ))}
        </View>
        <Text style={[text(17, 400, colors.white, 1.5), styles.recordSum, css('record-sum')]}>
          {stats.is_over
            ? `${total} spelade tillsammans ${matches}. Det blev ${goals}.`
            : `${total} har hittills spelat ${matches}. Det har blivit ${goals}.`}
        </Text>
      </Inner>
    </View>
  );
}

/** The team of the week, and two teams to compare */
function TwoWalls({ weekly, derby }: { weekly: Team | null; derby: Numbered[] }) {
  const [first, second] = derby;
  if (!weekly && !first) return null;
  return (
    <Part>
      <View style={[styles.pair, css('pair')]}>
        {weekly && (
          <Wall of={weekly} href={teamPath(weekly.team_id)} style={[styles.big, css('big-wall')]} testID="weekly-team">
            <Shirt of={weekly.shirt} shadow label={spokenPlace(weekly)} style={[styles.bigShirt, css('big-shirt')]} />
            <WallText of={weekly}>
              <Heading level={2} size={40} color={weekly.wall_text} style={css('big-title')}>Veckans tröja</Heading>
              <Text style={[text(16, 500, weekly.wall_text, 1.4), styles.bigText, css('big-text')]}>
                {weekly.team_name} har nummer {weekly.rank} på ryggen, med {weekly.wins} {weekly.wins === 1 ? 'vinst' : 'vinster'} på{' '}
                {weekly.matches_played} {weekly.matches_played === 1 ? 'match' : 'matcher'} i {seriesName(weekly)}. Varje måndag
                lottar vi fram en ny tröja.
              </Text>
              <ButtonLook title="Se laget" />
            </WallText>
          </Wall>
        )}
        {second && (
          <Wall
            of={DARK_WALL}
            href={comparePath(first.team_id, second.team_id)}
            style={[styles.big, styles.versus, css('big-wall')]}
            testID="compare-teams-btn"
          >
            {derby.map((team, i) => (
              <Wall key={team.team_id} of={team} style={[styles.halfWall, i ? styles.right : styles.left]}>
                <Shirt of={team.shirt} shadow label={spokenPlace(team)} style={[styles.halfShirt, css('half-shirt')]} />
              </Wall>
            ))}
            <WallText of={{ wall: colors.ink, wall_text: colors.white }}>
              <Heading level={2} size={40} color={colors.white} style={css('big-title')}>{first.short_name} mot {second.short_name}</Heading>
              <Text style={[text(16, 500, colors.white, 1.4), styles.bigText, css('big-text')]}>
                {capital(places(Math.abs(first.rank - second.rank)))} skiljer lagen åt. Ställ vilka två lag du vill mot
                varandra, även om de spelar i olika serier.
              </Text>
              <ButtonLook title="Jämför lagen" />
            </WallText>
          </Wall>
        )}
      </View>
    </Part>
  );
}

function Counties({ teams }: { teams: Stats['county_winners'] }) {
  const [isAll, setIsAll] = useState(false);
  return (
    <Part>
      <SectionTitle>Bäst i varje län</SectionTitle>
      <LockerRoom teams={teams} detail={(team) => countyName(team.county)} isWide isShort={!isAll} testID="county-winner" />
      {!isAll && (
        <Button
          title={`Visa alla ${teams.length} län`}
          kind="light"
          onPress={() => setIsAll(true)}
          style={[styles.more, css('narrow')]}
          testID="all-counties-btn"
        />
      )}
    </Part>
  );
}

/** The latest post and the ads, if there are any */
function BlogAndAds() {
  const { data: blog } = useApi<BlogAnswer>('/blog');
  const ads = useAds();
  const post = blog?.posts[0];
  if (!post && !ads.length) return null;
  return (
    <Part>
      <Columns style={styles.columns}>
        {post && (
          <View>
            <SectionTitle link={{ title: 'Alla inlägg', href: '/blogg' }}>Från bloggen</SectionTitle>
            <PostCard post={post} teams={blog.teams} testID="home-blog" />
          </View>
        )}
        {!!ads.length && <View style={styles.columns}><Ads ads={ads} /></View>}
      </Columns>
    </Part>
  );
}

const styles = StyleSheet.create({
  about: { marginBottom: 10 },
  more: { marginTop: 18 },
  top: { marginTop: 14 },
  empty: { paddingVertical: 34 },
  rockets: { gap: 10, marginTop: 14 },
  rocket: { height: 148, borderRadius: 18 },
  rocketShirt: { position: 'absolute', width: 208, right: -8, top: -14 },
  rocketText: { position: 'absolute', left: 18, right: 180, bottom: 16 },
  rocketName: { marginTop: 8 },
  black: { marginTop: 56, paddingTop: 44, paddingBottom: 46, backgroundColor: colors.ink },
  records: {
    marginTop: 22,
    ...(Platform.OS !== 'web' && { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 30 }),
  },
  half: { width: '47%' },
  recordText: { marginTop: 10 },
  recordTeam: { flexDirection: 'row', alignItems: 'center', gap: 9, minHeight: 48, marginTop: 6 },
  recordShirt: { width: 38 },
  recordName: { flexShrink: 1 },
  recordSum: { marginTop: 30, paddingTop: 20, borderTopWidth: 1, borderTopColor: '#454a52' },
  pair: { gap: 12 },
  big: { minHeight: 535, borderRadius: 18 },
  bigShirt: { position: 'absolute', left: '50%', top: 22, width: 320, transform: [{ translateX: '-50%' }] },
  bigText: { marginTop: 8, marginBottom: 14, maxWidth: 420 },
  versus: { minHeight: 450 },
  halfWall: { position: 'absolute', top: 0, bottom: 0, width: '50%' },
  left: { left: 0 },
  right: { right: 0 },
  halfShirt: { position: 'absolute', left: '50%', top: 34, width: 214, transform: [{ translateX: '-50%' }] },
  columns: { gap: 34 },
});
