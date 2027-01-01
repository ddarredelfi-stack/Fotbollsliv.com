import { router, useLocalSearchParams, type Href } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading, Missing } from '../../components/ErrorState';
import { Ways, type Way } from '../../components/Groups';
import { Icon } from '../../components/Icon';
import { Later } from '../../components/Later';
import { Inner, Part } from '../../components/Layout';
import { NewsList, type NewsAnswer } from '../../components/News';
import { notify } from '../../components/Notice';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { Button, Press } from '../../components/Press';
import { TeamSearch } from '../../components/Search';
import { Shirt } from '../../components/Shirt';
import { Sum } from '../../components/Sum';
import { TeamList } from '../../components/Teams';
import { SectionTitle, Title } from '../../components/Texts';
import { Wall } from '../../components/Wall';
import { useApi } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { SITE_URL } from '../../lib/config';
import { errorMessage, errorStatus } from '../../lib/errors';
import {
  capital, countyName, daysOf, divisionInText, divisionName, inWords, lastYear, newsOf, number, place, placeAmong, points,
  seriesName, signed,
} from '../../lib/format';
import { useToday } from '../../lib/navigation';
import { useSeason } from '../../lib/seasons';
import { share } from '../../lib/share';
import { comparePath, hasNumber, teamPath, type Player, type Start, type Team } from '../../lib/teams';
import { colors, css, heading, text, vw } from '../../lib/theme';

type Year = {
  season: number;
  total: number;
  /** What the team was called then, if that was something else */
  name?: string;
} & (
  | Pick<Team, 'division' | 'league_group' | 'wins' | 'draws' | 'losses' | 'weighted_points' | 'shirt'> & { rank: number }
  | { rank: null } // The team was not in the table, or it has not begun
);

/** Another club, and the season that the two of them became one */
type OtherClub = Pick<Team, 'team_id' | 'team_name'> & { season: number };

interface TeamPage {
  /** The latest season that the team was in the table */
  season: number;
  team: Team;
  /** How many teams that have a number, and how many that wait for theirs */
  total: number;
  waiting: number;
  is_over: boolean;
  /** When the team begins: this season if it waits for its number, and otherwise the next one, when this is over */
  start: Start | null;
  arena: string | null;
  neighbours: Team[];
  /** Its place among the teams in the same county. No rank if it waits for its number. */
  county: { total: number; rank: number | null } | null;
  /** The closest teams on the map, with kilometres */
  nearby: (Team & { distance: number })[];
  /** How many teams in a higher division that are behind this one */
  ahead_of: { division: string; teams: number } | null;
  history: Year[];
  scorers: Player[];
  /** Where to read more. No series if its season has not begun, and no county if this is the only team in it. */
  pages: {
    series: { name: string; slug: string } | null;
    county: string | null;
    derbies: { slug: string; names: [string, string] }[];
  };
  /** What it has been called before, with the last season that it was. Most teams have nothing of this. */
  former?: { name: string; until: number }[];
  /** What it is called now, if that is something else than in its latest season */
  renamed?: { name: string; season: number };
  /** The clubs that have gone into this one */
  joined?: OtherClub[];
  /** The club that this one has gone into */
  merged?: OtherClub;
}

/** One page for each team when the site is built. The others, like new teams, use the page for "[slug]". */
export async function generateStaticParams(): Promise<{ slug: string }[]> {
  if (process.env.EXPO_OS !== 'web') return [];
  // With import() it is not a part of what visitors download
  const { default: pages } = await import('../../data/pages.json');
  return Object.keys(pages).filter((path) => path.startsWith('/teams/')).map((path) => ({ slug: path.split('/')[2] }));
}

export default function TeamScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { latest } = useSeason();
  const today = useToday();
  const { data, error } = useApi<TeamPage>(`/teams/${encodeURIComponent(slug)}`);
  const teamId = data?.team.team_id;

  // Links from before have other names in them. The server knows which team it is.
  useEffect(() => {
    if (teamId && teamId !== slug) router.replace(teamPath(teamId) as Href);
  }, [teamId, slug]);

  if (!data) {
    const isMissing = errorStatus(error) === 404;
    return (
      <Page title="Laget" description="Ett lag i supermaratontabellen." isFull={isMissing} isHidden={isMissing}>
        {isMissing ? (
          <Missing
            title="Laget finns inte"
            about="Det kan spela i en serie som inte är med än, eller ha bytt namn. Sök efter laget i stället."
            shirt="gone"
            isPage
          >
            <TeamSearch style={styles.search} testID="missing-search" />
          </Missing>
        ) : error ? <ErrorState error={error} title="Laget gick inte att hämta" /> : <Loading title="Hämtar laget." />}
      </Page>
    );
  }

  const {
    team, season, total, waiting, is_over: isOver, start, arena, neighbours, county, nearby, ahead_of: ahead, history, scorers, merged,
    pages,
  } = data;
  const isLatest = season === latest;
  const isNumbered = hasNumber(team);
  const position = neighbours.findIndex(({ team_id }) => team_id === teamId);
  const home = [arena, team.town && !arena?.includes(team.town) && team.town].filter(Boolean).join(', ');
  const inCounty = county?.rank ? `${county.rank === 1 && county.total > 1 ? ' och bäst' : `, ${place(county.rank)}`} i ${countyName(team.county)}` : '';
  const days = daysOf(start, today);
  const begins = days && (start!.series ? `${capital(start!.series)} börjar ${days}` : `Säsongen ${start!.season} börjar ${days}`);
  const news = merged ? `Gick ihop med ${merged.team_name} inför ${merged.season}.` : [
    !isLatest && `Laget är inte med i tabellen ${latest}`,
    isLatest && !isNumbered && begins,
    isNumbered && !!waiting && `Än så länge har ${number(total)} av ${number(total + waiting)} lag spelat`,
    isLatest && isNumbered && newsOf(team, season),
    isLatest && !isOver && lastYear(team, season),
    ahead && `Före ${inWords(ahead.teams)} lag i ${divisionName(ahead.division)}`,
    isLatest && isOver && begins && `${begins}${start!.series ? ', och då får laget ett nytt nummer' : ''}`,
  ].filter(Boolean).join('. ');

  return (
    <Page
      title={isNumbered ? `${team.team_name} har nummer ${team.rank}${isLatest ? '' : ` ${season}`}` : `${team.team_name} säsongen ${season}`}
      description={isNumbered
        ? `${team.team_name} i ${seriesName(team)}: plats ${team.rank} av ${total} i supermaratontabellen ${season}, med ${team.points} poäng och ${signed(team.goal_difference)} i målskillnad.`
        : `${team.team_name} i ${seriesName(team)} får sitt nummer i supermaratontabellen ${season} efter sin första match.`}
      image={`/api/share/${team.team_id}.jpg`}
      facts={{
        '@graph': [
          {
            '@type': 'SportsTeam',
            name: team.team_name,
            sport: 'Fotboll',
            ...(team.county && { location: { '@type': 'AdministrativeArea', name: countyName(team.county) } }),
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
      isFull
    >
      <View style={css('team')}>
        <Wall of={team} isTop style={[styles.wall, css('team-wall')]}>
          <Shirt
            of={team.shirt}
            shadow
            isFirst
            label={`Tröja i lagets färger med ${team.short_name}${isNumbered ? ` och nummer ${team.rank}` : ''} på ryggen`}
            style={[styles.shirt, css('team-shirt')]}
          />
          {isNumbered && (
            <View role="navigation" aria-label="Lagen före och efter i tabellen" style={[styles.neighbours, css('neighbours')]}>
              <Neighbour team={neighbours[position - 1]} isBefore />
              <Neighbour team={neighbours[position + 1]} />
            </View>
          )}
        </Wall>

        <Inner style={[styles.content, css('team-content')]}>
          <Title style={styles.name}>{team.team_name}</Title>
          <Text style={[text(16, 400, colors.muted, 1.5), styles.series]}>{seriesName(team)}{home && `. ${home}`}</Text>
          <AboutTheClub {...data} />
          <Text style={[text(21, 800, colors.ink, 1.25), styles.rank, css('team-rank balance')]} testID="team-rank">
            {isNumbered
              ? `${placeAmong(team.rank, total)}${isLatest && !isOver ? '' : ` ${season}`}${inCounty}`
              : 'Får sitt nummer efter första matchen'}
          </Text>
          <Text style={[text(16, 400, colors.muted, 1.4), styles.news]}>{news}</Text>
          <Actions
            team={team}
            about={isNumbered
              ? `${team.team_name} ${isLatest ? 'har' : 'hade'} nummer ${team.rank} bland ${number(total)} lag${isLatest ? '' : ` ${season}`}.`
              : `${team.team_name} får sitt nummer för ${season} efter första matchen.`}
            opponent={nearby[0] ?? neighbours.find(({ team_id }) => team_id !== teamId)}
            merged={merged}
          />

          {!!team.matches_played && (
            <View style={styles.facts}>
              <Fact title="Vinster">{team.wins}</Fact>
              <Fact title="Oavgjorda">{team.draws}</Fact>
              <Fact title="Förluster">{team.losses}</Fact>
              <Fact title="Mål">{team.goals_for}–{team.goals_against}</Fact>
            </View>
          )}

          {isNumbered && (
            <Part>
              <SectionTitle>Så räknas platsen</SectionTitle>
              <Sum
                parts={[
                  [`${team.points}`, 'poäng'], '×', [points(team.multiplier), divisionName(team.division)], '=',
                  [points(team.weighted_points), 'viktade poäng'],
                ]}
                style={styles.sum}
                testID="weighted-points"
              />
            </Part>
          )}

          <Later>
            <TeamNews teamId={team.team_id} />

            {isNumbered && (
              <Part>
                <SectionTitle>Närmast i tabellen</SectionTitle>
                <TeamList teams={neighbours} current={team.team_id} testID="neighbour" />
              </Part>
            )}

            {!!scorers.length && (
              <Part>
                <SectionTitle>Målskyttar</SectionTitle>
                <PlayerList
                  players={scorers}
                  detail={(player) => `${place(player.rank)} i skytteligan`}
                  value={(player) => `${player.goals} mål`}
                  testID="team-scorer"
                />
              </Part>
            )}

            <Part>
              <SectionTitle>År för år</SectionTitle>
              {history.map((year) => (
                <YearRow
                  key={`${year.season} ${year.name}`}
                  year={year}
                  merged={merged?.season === year.season ? merged : undefined}
                  isWaiting={year.season === season}
                />
              ))}
            </Part>

            {!!nearby.length && (
              <Part>
                <SectionTitle>Lagen runt hörnet</SectionTitle>
                <TeamList teams={nearby} detail={distance} testID="nearby" />
                {isLatest && county && pages.county && (
                  <Button
                    title={`Alla ${county.total} lag i ${countyName(team.county)}`}
                    kind="light"
                    href={`/lan/${pages.county}`}
                    style={styles.more}
                    testID="county"
                  />
                )}
              </Part>
            )}

            {pages.series && (
              <Part>
                <SectionTitle>{pages.derbies.length ? 'Serien och derbyna' : 'Serien'}</SectionTitle>
                <Ways ways={[
                  [`/serie/${pages.series.slug}`, pages.series.name],
                  ...pages.derbies.map(({ slug: derby, names }): Way => [`/derby/${derby}`, names.join(' mot ')]),
                ]}
                />
              </Part>
            )}
          </Later>
        </Inner>
      </View>
    </Page>
  );
}

const distance = (team: Team) => {
  const { distance: kilometres } = team as TeamPage['nearby'][number];
  return kilometres ? `${number(kilometres)} km` : 'Samma ort';
};

/** The team before or after this one in the table. The first and the last only have one. */
function Neighbour({ team, isBefore }: { team?: Team; isBefore?: boolean }) {
  if (!team) return <View />;
  return (
    <Press
      href={teamPath(team.team_id)}
      style={[styles.neighbour, css('white-button')]}
      aria-label={`Plats ${team.rank}, ${team.team_name}`}
      testID={isBefore ? 'team-before' : 'team-after'}
    >
      {isBefore && <Icon name="previous" size={16} weight={2.8} />}
      <Text style={heading(18)}>{team.rank}</Text>
      <Text style={[text(15, 650), styles.neighbourName]} numberOfLines={1}>{team.short_name}</Text>
      {!isBefore && <Icon name="next" size={16} weight={2.8} />}
    </Press>
  );
}

/** Other names, and other clubs that have gone into this one */
function AboutTheClub({ former = [], renamed, joined = [] }: TeamPage) {
  const about = [
    former.length && `Hette ${former.map(({ name, until }) => `${name} till och med ${until}`).join(' och ')}.`,
    renamed && `Heter ${renamed.name} från och med ${renamed.season}.`,
    ...joined.map((club) => `${club.team_name} gick in i klubben inför ${club.season}.`),
  ].filter(Boolean).join(' ');
  return about ? <Text style={text(16, 400, colors.muted, 1.5)} testID="about-the-club">{about}</Text> : null;
}

function Actions({ team, about, opponent, merged }: {
  team: Team;
  /** What is sent together with the link */
  about: string;
  opponent?: Team;
  /** Nobody can begin to follow a club that has gone into another one */
  merged?: OtherClub;
}) {
  const { followed, follow } = useAuth();
  const [isWaiting, setIsWaiting] = useState(false);
  const isFollowed = followed.includes(team.team_id);

  const toggle = async () => {
    setIsWaiting(true);
    try {
      await follow(team.team_id, !isFollowed);
      notify(isFollowed ? 'Du följer inte laget längre.' : 'Laget ligger nu under Mitt lag.');
    } catch (error) {
      notify(errorMessage(error));
    }
    setIsWaiting(false);
  };

  return (
    <View style={[styles.actions, css('actions')]}>
      {merged && <Button title={`Till ${merged.team_name}`} href={teamPath(merged.team_id)} style={styles.first} testID="merged-btn" />}
      <Button
        title="Dela tröjan"
        icon="share"
        kind={merged ? 'light' : 'dark'}
        onPress={async () => notify(await share(about, teamPath(team.team_id)))}
        style={merged ? styles.action : styles.first}
        testID="share-btn"
      />
      {!merged && (
        <Button
          title={isFollowed ? 'Du följer laget' : 'Följ laget'}
          kind="light"
          onPress={toggle}
          isWaiting={isWaiting}
          isOn={isFollowed}
          style={styles.action}
          testID="follow-team-btn"
        />
      )}
      <Button
        title="Jämför"
        kind="light"
        href={comparePath(team.team_id, opponent?.team_id)}
        style={styles.action}
        testID="team-compare-btn"
      />
    </View>
  );
}

function Fact({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.fact}>
      <Text style={text(14, 400, colors.muted, 1.5)}>{title}</Text>
      <Text style={heading(29, colors.ink, 1.05)}>{children}</Text>
    </View>
  );
}

function TeamNews({ teamId }: { teamId: string }) {
  const { data } = useApi<NewsAnswer>('/news');
  const items = data?.items.filter((item) => item.teams.includes(teamId)).slice(0, 3);
  if (!data || !items?.length) return null;
  return (
    <Part>
      <SectionTitle>Nyheter om laget</SectionTitle>
      <NewsList items={items} teams={data.teams} testID="team-news" />
    </Part>
  );
}

/** A team without a place in the season that the page is about has not played yet */
function YearRow({ year, merged, isWaiting }: { year: Year; merged?: OtherClub; isWaiting: boolean }) {
  const isIn = year.rank !== null;
  const series = isIn && (year.name ? `Som ${year.name} i ${divisionInText(seriesName(year))}` : seriesName(year));
  return (
    <View style={styles.year} testID={`year-${year.season}`}>
      <Shirt
        of={isIn ? year.shirt : 'empty-row'}
        size="row"
        label={isIn ? `Plats ${year.rank}.` : ''}
        style={styles.small}
      />
      <View style={styles.yearText}>
        <Text style={text(17, 700, colors.ink, 1.2)}>{year.season}</Text>
        <Text style={text(14, 400, colors.muted)}>
          {isIn ? `${series}, ${year.wins}–${year.draws}–${year.losses}`
            : merged ? `Gick ihop med ${merged.team_name}`
            : isWaiting ? 'Har inte börjat än' : 'Spelade i en serie som inte var med'}
        </Text>
      </View>
      <Text style={heading(22)}>{isIn ? points(year.weighted_points) : '–'}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  search: { alignSelf: 'stretch', width: '100%', maxWidth: 460, marginTop: 20, marginHorizontal: 'auto' },
  wall: { height: vw(118, 540) },
  shirt: { position: 'absolute', left: '50%', top: 66, width: vw(116, 500), transform: [{ translateX: '-50%' }] },
  neighbours: {
    position: 'absolute', left: 12, right: 12, bottom: 12, flexDirection: 'row', justifyContent: 'space-between', gap: 12,
  },
  neighbour: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    minHeight: 44,
    paddingHorizontal: 15,
    borderRadius: 22,
    backgroundColor: colors.white,
    flexShrink: 1,
  },
  neighbourName: { flexShrink: 1 },
  content: { paddingTop: 24 },
  name: { fontSize: vw(12.4, 49) },
  series: { marginTop: 8 },
  rank: { marginTop: 16 },
  news: { marginTop: 3 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 18 },
  first: { flexGrow: 1, flexBasis: '100%' },
  action: { flexGrow: 1 },
  facts: {
    flexDirection: 'row', marginTop: 24, borderTopWidth: 1, borderBottomWidth: 1, borderColor: colors.line,
  },
  fact: { flex: 1, paddingVertical: 13 },
  sum: { marginTop: 10 },
  more: { marginTop: 18 },
  year: {
    flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 66, borderBottomWidth: 1, borderBottomColor: colors.line,
  },
  small: { width: 50 },
  yearText: { flex: 1, minWidth: 0 },
});
