import Constants from 'expo-constants';
import React, { useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Icon } from '../../components/Icon';
import { Columns, Part } from '../../components/Layout';
import { NewsList, type NewsAnswer } from '../../components/News';
import { notify } from '../../components/Notice';
import { Page } from '../../components/Page';
import { Button, Press, TextLink } from '../../components/Press';
import { TeamSearch } from '../../components/Search';
import { Shirt } from '../../components/Shirt';
import { spokenPlace } from '../../components/Teams';
import { Intro, SectionTitle, Spoken, Title } from '../../components/Texts';
import { Toggle } from '../../components/Toggle';
import { useApi } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { errorMessage } from '../../lib/errors';
import { daysOf, lastYear, newsOf } from '../../lib/format';
import { MORE, useToday } from '../../lib/navigation';
import { canNotify, useNotifications } from '../../lib/notifications';
import { useSeason } from '../../lib/seasons';
import { teamPath, type Start, type Team } from '../../lib/teams';
import { bleed, colors, css, heading, text, vw } from '../../lib/theme';
import { checkForUpdates } from '../../lib/updates';

const isWeb = Platform.OS === 'web';

/** The team as it was in the latest season it has, and what it waits for */
type MyTeam = Team & { season: number; start: Start | null };

export default function MyTeamsScreen() {
  const { user, followed, follow, canLogIn } = useAuth();
  const { latest } = useSeason();
  const today = useToday();
  const [isAdding, setIsAdding] = useState(false);
  const { data, error } = useApi<{ teams: MyTeam[] }>(
    '/teams', { ids: followed.join(',') }, { enabled: !!followed.length, keepPrevious: true }
  );
  const teams = followed.flatMap((id) => data?.teams.find(({ team_id }) => team_id === id) ?? []);

  const change = async (team: { team_id: string; team_name: string }, isOn: boolean) => {
    try {
      await follow(team.team_id, isOn);
      setIsAdding(false);
      notify(isOn ? `Du följer ${team.team_name}.` : `Du följer inte ${team.team_name} längre.`);
    } catch (problem) {
      notify(errorMessage(problem));
    }
  };

  // On the site the way to the account is at the top too, so those who are new there only see the search
  const showsAccount = !!user || (canLogIn && (!isWeb || !!followed.length));
  const aboutTheTeams = !!followed.length && (
    <>
      <Latest followed={followed} names={teams.map((team) => team.team_name)} isWide={!showsAccount} />
      {canNotify && <Notifications />}
    </>
  );

  const newsAbout = (team: MyTeam) => {
    if (team.season !== latest) return `Säsongen ${team.season}`;
    if (team.rank) return newsOf(team, team.season) || lastYear(team, team.season);
    const days = daysOf(team.start, today);
    return days ? `Börjar ${days}` : 'Har inte börjat än';
  };

  const search = {
    label: 'Sök laget du vill följa',
    button: 'Följ',
    onPick: (team: Team) => change(team, true),
    testID: 'my-team-search',
  };

  return (
    <Page
      title="Mitt lag"
      description="Följ ditt lag på Fotbollsliv och se vilken plats det har i Sverige. Du behöver inget konto."
      isTab
    >
      {!followed.length ? (
        <View style={css('question free')}>
          <Shirt of="question" isFirst style={[styles.question, css('question-shirt')]} />
          <View>
            <Title>Vilket är ditt lag?</Title>
            <Intro>
              Följ ett eller flera lag, så samlas {canNotify ? 'platsen, nyheterna och notiserna' : 'platsen och nyheterna'} här.
              Du behöver inget konto.
            </Intro>
            <TeamSearch {...search} style={[styles.search, css('question-search')]} />
          </View>
        </View>
      ) : (
        <>
          <Title>{followed.length > 1 ? 'Mina lag' : 'Mitt lag'}</Title>
          {!data ? (error ? <ErrorState error={error} title="Dina lag gick inte att hämta" /> : <Loading title="Hämtar dina lag." />) : (
            <View role="list" style={[styles.lockers, bleed, css('lockers free')]} testID="followed-teams">
              {teams.map((team) => (
                <View role="listitem" key={team.team_id} style={styles.locker}>
                  <Press href={teamPath(team.team_id)}>
                    <Shirt of={team.shirt} label={spokenPlace(team)} style={styles.shirt} />
                    <Text style={[heading(24, colors.ink, 1), styles.name, css('locker-name hover')]}>{team.short_name}</Text>
                    <Text style={[text(15, 400, colors.onSurface), styles.news, css('locker-text')]}>{newsAbout(team)}</Text>
                  </Press>
                  <Press onPress={() => change(team, false)} style={styles.stop} testID={`unfollow-${team.team_id}`}>
                    <Text style={[text(15, 650, colors.onSurface), styles.underlined]}>
                      Sluta följa<Spoken> {team.team_name}</Spoken>
                    </Text>
                  </Press>
                </View>
              ))}
              <View role="listitem" style={styles.locker}>
                <Press onPress={() => setIsAdding(!isAdding)} aria-expanded={isAdding} testID="add-team-btn">
                  <View>
                    <Shirt of="empty" style={styles.shirt} />
                    <View style={styles.plus}><Icon name="add" size={28} color={colors.white} weight={2.6} /></View>
                  </View>
                  <Text style={[heading(24, colors.ink, 1), styles.name, css('locker-name hover')]}>Följ ett lag till</Text>
                </Press>
              </View>
            </View>
          )}
          {isAdding && <TeamSearch {...search} autoFocus style={[styles.another, css('question-search')]} />}
        </>
      )}

      {showsAccount ? <Columns isEven>{aboutTheTeams}<Account /></Columns> : aboutTheTeams}

      {!isWeb && (
        <Part>
          {MORE.map(({ title, href }) => <TextLink key={title} title={title} href={href} />)}
          <Text style={text(14, 400, colors.muted)}>Version {Constants.expoConfig?.version}</Text>
        </Part>
      )}
    </Page>
  );
}

/** What has been written about the teams, and what has happened to them since the last time somebody looked */
function Latest({ followed, names, isWide }: { followed: string[]; names: string[]; isWide: boolean }) {
  const { data } = useApi<NewsAnswer>('/news');
  const [updates, setUpdates] = useState<string[]>([]);
  const [isWaiting, setIsWaiting] = useState(false);
  const news = data?.items.filter((item) => item.teams.some((id) => followed.includes(id))).slice(0, 6) ?? [];

  const check = async () => {
    setIsWaiting(true);
    try {
      const found = await checkForUpdates(followed);
      setUpdates(found.length ? found : ['Inget nytt sedan sist.']);
    } catch (error) {
      setUpdates([errorMessage(error)]);
    }
    setIsWaiting(false);
  };

  return (
    <Part>
      <SectionTitle>Nytt om {followed.length > 1 ? 'dina lag' : 'ditt lag'}</SectionTitle>
      {news.length ? <NewsList items={news} teams={data!.teams} isWide={isWide} testID="my-news" /> : (
        <Text style={[text(16, 400, colors.muted), styles.empty]}>
          {data ? `Inga nyheter om ${names.length === 1 ? names[0] : 'dina lag'} just nu.` : ' '}
        </Text>
      )}
      <View aria-live="polite" testID="updates">
        {updates.map((update) => <Text key={update} style={[text(16), styles.update]}>{update}</Text>)}
      </View>
      <TextLink
        title={`Har ${followed.length > 1 ? 'lagen' : 'laget'} spelat sedan sist?`}
        onPress={check}
        isWaiting={isWaiting}
        style={styles.check}
        testID="check-updates-btn"
      />
    </Part>
  );
}

function Account() {
  const { user, logout, canRegister } = useAuth();
  return (
    <Part>
      <SectionTitle
        about={user
          ? `Du är inloggad som ${user.name} (${user.email}).`
          : 'Med ett konto kommer dina lag med när du byter telefon eller dator.'}
      >
        Ditt konto
      </SectionTitle>
      <View style={[styles.buttons, css('actions')]}>
        {user ? <Button title="Logga ut" kind="light" onPress={logout} testID="logout-btn" /> : (
          <>
            {canRegister && (
              <Button title="Skapa konto" href="/login?nytt=1" style={styles.grow} testID="register-btn" />
            )}
            <Button title="Logga in" kind="light" href="/login" style={styles.grow} testID="login-btn" />
          </>
        )}
      </View>
    </Part>
  );
}

/** Only in the apps, since a browser can not get our notifications */
function Notifications() {
  const { notificationsEnabled, toggleNotifications } = useNotifications();
  return (
    <Part>
      <SectionTitle about="Vi skickar bara det du väljer här.">Notiser</SectionTitle>
      <View style={styles.setting}>
        <View style={styles.grow}>
          <Text style={text(16, 700, colors.ink, 1.25)}>Nytt nummer</Text>
          <Text style={text(14, 400, colors.muted)}>När laget har spelat och fått en ny plats i tabellen</Text>
        </View>
        <Toggle
          label="Nytt nummer"
          isOn={notificationsEnabled}
          onChange={async () => notify(await toggleNotifications())}
          testID="toggle-notifications-btn"
        />
      </View>
    </Part>
  );
}

const styles = StyleSheet.create({
  question: { width: vw(74, 460), alignSelf: 'center', marginTop: 6, marginBottom: 22 },
  search: { marginTop: 18 },
  another: { marginTop: 22 },
  lockers: {
    marginTop: 20,
    paddingTop: 26,
    paddingHorizontal: 14,
    paddingBottom: 24,
    backgroundColor: colors.surface,
    ...(!isWeb && { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 26 }),
  },
  locker: { alignItems: 'stretch', ...(!isWeb && { width: '48%' }) },
  shirt: { width: '100%', maxWidth: 380, alignSelf: 'center' },
  name: { marginTop: 10, textAlign: 'center' },
  news: { marginTop: 4, textAlign: 'center' },
  stop: { minHeight: 44, paddingHorizontal: 12, alignItems: 'center', justifyContent: 'center' },
  underlined: { textDecorationLine: 'underline' },
  plus: {
    position: 'absolute',
    left: '50%',
    top: '46%',
    width: 64,
    height: 64,
    marginLeft: -32,
    marginTop: -32,
    borderRadius: 32,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.ink,
  },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 8 },
  grow: { flexGrow: 1, flexShrink: 1 },
  empty: { paddingVertical: 16 },
  update: { marginTop: 12 },
  check: { marginTop: 6 },
  setting: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 16,
    minHeight: 66,
    paddingVertical: 9,
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: colors.line,
  },
});
