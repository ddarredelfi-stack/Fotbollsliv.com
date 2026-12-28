import React from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Columns, Narrow, Wide } from '../../components/Layout';
import { NewsList, type Article } from '../../components/News';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { Press, TextLink } from '../../components/Press';
import { ClimbScarf, HangingScarf, LONGEST, MiniScarf, RowScarf } from '../../components/Scarf';
import { TeamSearch } from '../../components/Search';
import { TeamList } from '../../components/Teams';
import { Card, Intro, SectionTitle, Title } from '../../components/Texts';
import { address, useApi } from '../../lib/api';
import { BACKEND_URL } from '../../lib/config';
import { divisionName, number, points, signed } from '../../lib/format';
import { useSeason } from '../../lib/seasons';
import { teamPath, type Player, type Team } from '../../lib/teams';
import { bleed, colors, css, text } from '../../lib/theme';

type StatsTeam = Pick<
  Team, 'team_id' | 'team_name' | 'colors' | 'rank' | 'last_rank' | 'division' | 'goals_for' | 'goals_against' |
  'goal_difference' | 'weighted_points' | 'wins' | 'matches_played'
>;

interface Stats {
  total_teams: number;
  total_goals: number;
  total_matches: number;
  division_names: string[];
  division_counts: Record<string, number>;
  most_goals_team: StatsTeam | null;
  best_defense_team: StatsTeam | null;
  best_goal_diff_team: StatsTeam | null;
  best_win_pct_team: StatsTeam | null;
  climber: StatsTeam | null;
  week: number;
  weekly_team: StatsTeam | null;
}

const ROWS = 5; // Scarves under each other on a phone, and teams in the lists
const HANGING = 12; // Scarves next to each other on a computer

export default function HomeScreen() {
  const { season, chosen, linkTo } = useSeason();
  const options = { keepPrevious: true };
  const table = useApi<{ entries: Team[] }>('/marathon-table', { per_page: HANGING + ROWS, season: chosen }, options);
  const stats = useApi<Stats>('/stats', { season: chosen }, options).data;
  const scorers = useApi<{ players: Player[] }>('/top-scorers', { limit: ROWS, season: chosen }, options).data?.players;

  const teams = table.data?.entries ?? [];
  const all = stats ? `Se alla ${stats.total_teams} lag` : 'Se hela tabellen';
  const lowest = stats?.division_names.at(-1);

  return (
    <Page
      title="Fotbollsliv – alla svenska herrlag i en gemensam tabell"
      description={`Var hänger din halsduk? ${stats?.total_teams ?? 'Alla'} svenska herrlag, från Allsvenskan till ${lowest?.toLowerCase()}, i en gemensam tabell. Sök upp ditt lag och se vilken plats det har i Sverige.`}
      facts={{ '@type': 'WebSite', name: 'Fotbollsliv', inLanguage: 'sv' }}
      withSeasons
      isTab
    >
      <View style={css('hero')}>
        <View style={[styles.hero, css('hero-text')]}>
          <Title>Var hänger din halsduk?</Title>
          <Intro>
            Alla svenska herrlag i en gemensam tabell.
            <Text style={css('wide-text')}> Halsdukens längd visar lagets viktade poäng {season}.</Text>
          </Intro>
          <TeamSearch season={chosen} testID="home-search" />
          <Wide>
            <Rocket team={stats?.climber} season={chosen} />
          </Wide>
        </View>
        <Wide style={styles.rail}>
          <View style={styles.rod} />
          <View role="list" style={styles.scarves}>
            {teams.slice(0, HANGING).map((team) => (
              <View role="listitem" key={team.team_id} style={styles.hanging}>
                <Press href={teamPath(team.team_id, chosen)} aria-label={label(team)} style={css('pull')}>
                  <HangingScarf
                    wool={team.colors}
                    place={team.rank}
                    name={team.team_name}
                    length={(LONGEST * team.weighted_points) / (teams[0].weighted_points || 1)}
                  />
                  <Text style={[text(15, 700), styles.under, css('under')]}>{points(team.weighted_points)}</Text>
                </Press>
              </View>
            ))}
          </View>
        </Wide>
      </View>

      {!teams.length && (table.error ? <ErrorState error={table.error} /> : <Loading />)}

      <Narrow style={styles.first}>
        <View role="list" style={[bleed, styles.rows]}>
          {teams.slice(0, ROWS).map((team) => (
            <View role="listitem" key={team.team_id}>
              <Press href={teamPath(team.team_id, chosen)} aria-label={label(team)}>
                <RowScarf wool={team.colors} place={team.rank} name={team.team_name} value={points(team.weighted_points)} />
              </Press>
            </View>
          ))}
        </View>
        <TeamList teams={teams.slice(ROWS, 2 * ROWS)} season={chosen} testID="top10-team" />
        <Links all={all} linkTo={linkTo} />
        <Rocket team={stats?.climber} season={chosen} />
      </Narrow>

      <Later style={styles.later}>
        <Columns lead style={css('late')}>
          <LatestNews />
          {stats?.weekly_team && (
            <Card>
              <SectionTitle>Veckans lag</SectionTitle>
              <Text style={text(16)}>
                Vecka {stats.week} lottades {stats.weekly_team.team_name} fram bland {stats.total_teams} lag. Laget har{' '}
                {points(stats.weekly_team.weighted_points)} viktade poäng, {stats.weekly_team.wins} vinster och{' '}
                {signed(stats.weekly_team.goal_difference)} i målskillnad.
              </Text>
              <View style={styles.weekly}>
                <MiniScarf wool={stats.weekly_team.colors} />
                <TextLink
                  title={stats.weekly_team.team_name}
                  href={teamPath(stats.weekly_team.team_id, chosen)}
                  testID="weekly-team"
                />
              </View>
            </Card>
          )}
        </Columns>

        <Columns lead>
          <Wide>
            <SectionTitle note="viktade poäng">Supermaratontabellen</SectionTitle>
            <TeamList teams={teams.slice(HANGING)} season={chosen} spread />
            <Links all={all} linkTo={linkTo} />
          </Wide>
          {!!scorers?.length && (
            <View>
              <SectionTitle note="viktade mål">Skytteligan</SectionTitle>
              <PlayerList players={scorers} season={chosen} testID="home-scorer" />
              <TextLink title="Se hela skytteligan" href={linkTo('/skytteliga')} />
            </View>
          )}
        </Columns>

        {stats && (
          <Columns style={css('late')}>
            <View>
              <SectionTitle>Bäst {season}</SectionTitle>
              <Best title="Flest mål" team={stats.most_goals_team} season={chosen} value={(t) => `${t.goals_for}`} />
              <Best title="Minst insläppta" team={stats.best_defense_team} season={chosen} value={(t) => `${t.goals_against}`} />
              <Best title="Målskillnad" team={stats.best_goal_diff_team} season={chosen} value={(t) => signed(t.goal_difference)} />
              <Best
                title="Andel vinster"
                team={stats.best_win_pct_team}
                season={chosen}
                value={(t) => `${Math.round((100 * t.wins) / t.matches_played)} %`}
              />
            </View>
            <View style={styles.numbers}>
              <SectionTitle>Säsongen i siffror</SectionTitle>
              <View style={styles.totals}>
                {([
                  [stats.total_teams, 'lag'], [stats.total_matches, 'matcher'], [stats.total_goals, 'mål'],
                ] as const).map(([count, title]) => (
                  <View key={title}>
                    <Text style={text(28, 700, colors.ink, 1.15)}>{number(count)}</Text>
                    <Text style={text(14, 400, colors.muted)}>{title}</Text>
                  </View>
                ))}
              </View>
              <View style={styles.divisions}>
                {stats.division_names.map((division) => (
                  <Press
                    key={division}
                    style={styles.division}
                    href={address('/tabell', { division, season: chosen })}
                  >
                    <Text style={text(15, 500)}>{divisionName(division)}</Text>
                    <Text style={text(15, 400, colors.muted)}>{stats.division_counts[division]} lag</Text>
                  </Press>
                ))}
              </View>
            </View>
          </Columns>
        )}

        <Blog />
        <Ads />
      </Later>
    </Page>
  );
}

const label = (team: Team) => `${team.rank}. ${team.team_name}, ${points(team.weighted_points)} viktade poäng`;

function Links({ all, linkTo }: { all: string; linkTo: (path: string) => string }) {
  return (
    <View style={styles.links}>
      <TextLink title={all} href={linkTo('/tabell')} testID="see-table-btn" />
      <TextLink title="Jämför två lag" href={linkTo('/jamfor')} testID="compare-teams-btn" />
    </View>
  );
}

function LatestNews() {
  const { data } = useApi<{ items: Article[] }>('/news');
  return (
    <View style={styles.news}>
      <SectionTitle>Nyheter</SectionTitle>
      <NewsList items={data?.items.slice(0, 3) ?? []} testID="home-news" />
      <TextLink title="Fler nyheter" href="/nyheter" />
    </View>
  );
}

/** The latest post, if there is one */
function Blog() {
  const post = useApi<{ posts: { title: string; category: string }[] }>('/blog').data?.posts[0];
  if (!post) return null;
  return (
    <View style={css('late')}>
      <SectionTitle>Från bloggen</SectionTitle>
      <Press href="/blogg" style={styles.post} testID="home-blog">
        <Text style={[text(18, 600), css('hover')]}>{post.title}</Text>
        {!!post.category && <Text style={text(14, 400, colors.muted)}>{post.category}</Text>}
      </Press>
    </View>
  );
}

function Ads() {
  const { data } = useApi<{ ads: { id: string; image_url: string; link_url: string }[] }>('/ads');
  return data?.ads.map((ad) => (
    <Press key={ad.id} href={ad.link_url || undefined} rel="sponsored" disabled={!ad.link_url} style={css('late')} testID="ad-banner">
      <Text style={text(12, 500, colors.muted)}>Annons</Text>
      <Image source={{ uri: BACKEND_URL + ad.image_url }} style={styles.ad} resizeMode="contain" alt="Annons" />
    </Press>
  ));
}

/** The team that has climbed the most in a year */
function Rocket({ team, season }: { team?: StatsTeam | null; season?: number }) {
  if (!team?.last_rank) return null;
  return (
    <Press href={teamPath(team.team_id, season)} testID="climber">
      <Card>
        <SectionTitle>Årets raket</SectionTitle>
        <Text style={text(16)}>
          {team.team_name} har klättrat från plats {team.last_rank} till plats {team.rank} på ett år.
        </Text>
        <View style={styles.climb}>
          <ClimbScarf wool={team.colors} from={team.last_rank} to={team.rank} />
        </View>
      </Card>
    </Press>
  );
}

function Best({ title, team, season, value }: {
  title: string; team: StatsTeam | null; season?: number; value: (team: StatsTeam) => string;
}) {
  if (!team) return null;
  return (
    <Press href={teamPath(team.team_id, season)} style={styles.best}>
      <MiniScarf wool={team.colors} />
      <View style={styles.bestName}>
        <Text style={text(16, 600, colors.ink, 1.25)} numberOfLines={1}>{team.team_name}</Text>
        <Text style={text(13, 400, colors.muted, 1.25)}>{title}</Text>
      </View>
      <Text style={text(16, 700)}>{value(team)}</Text>
    </Press>
  );
}

const styles = StyleSheet.create({
  hero: { gap: 16 },
  rail: { flex: 1 },
  rod: { height: 8, borderRadius: 4, backgroundColor: colors.ink },
  scarves: { flexDirection: 'row', gap: 12, paddingHorizontal: 6 },
  hanging: { flex: 1 },
  under: { textAlign: 'center', marginTop: 8 },
  first: { gap: 16, marginTop: -16 },
  rows: { gap: 5 },
  links: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 28 },
  later: { gap: 40 },
  climb: { marginTop: 6, maxWidth: 420 },
  // As high as it is with three articles, so that nothing moves when they arrive
  news: { minHeight: 280 },
  weekly: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  best: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 54,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  bestName: { flex: 1, minWidth: 0 },
  numbers: { gap: 8 },
  totals: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 32, rowGap: 12 },
  divisions: { marginTop: 8 },
  division: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    minHeight: 44,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  post: { minHeight: 44, justifyContent: 'center' },
  ad: { width: '100%', height: 120 },
});
