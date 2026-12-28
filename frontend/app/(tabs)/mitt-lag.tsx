import Constants from 'expo-constants';
import React, { useState } from 'react';
import { Platform, StyleSheet, Switch, Text, View } from 'react-native';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Page } from '../../components/Page';
import { Button, Press, TextLink } from '../../components/Press';
import { RowScarf } from '../../components/Scarf';
import { TeamSearch } from '../../components/Search';
import { Card, Intro, Paragraph, SectionTitle, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { errorMessage } from '../../lib/errors';
import { newsOfTheYear, points, seriesName } from '../../lib/format';
import { MORE } from '../../lib/navigation';
import { canNotify, useNotifications } from '../../lib/notifications';
import { useSeason } from '../../lib/seasons';
import { teamPath, type Team } from '../../lib/teams';
import { bleed, colors, css, text } from '../../lib/theme';
import { checkForUpdates } from '../../lib/updates';

const isWeb = Platform.OS === 'web';

export default function MyTeamsScreen() {
  const { user, followed, logout } = useAuth();
  const { latest } = useSeason();
  const { data, error } = useApi<{ teams: (Team & { season: number })[] }>(
    '/teams', { ids: followed.join(',') }, { enabled: !!followed.length, keepPrevious: true }
  );
  const teams = followed.length ? data?.teams : [];

  return (
    <Page
      title="Mitt lag"
      description="Följ ditt lag på Fotbollsliv och se vilken plats det har i Sverige. Du behöver inget konto."
      isTab
    >
      <View style={[styles.top, css('text')]}>
        <Title>{followed.length > 1 ? 'Mina lag' : 'Mitt lag'}</Title>
        {!followed.length && (
          <Intro>
            Sök upp ditt lag och tryck på Följ laget, så hamnar det här. Du behöver inget konto. Laget sparas i{' '}
            {isWeb ? 'den här webbläsaren' : 'telefonen'}.
          </Intro>
        )}
      </View>

      {!teams && (error ? <ErrorState error={error} /> : <Loading />)}
      {!!teams?.length && (
        <View style={[styles.teams, css('text')]} testID="followed-teams">
          {teams.map((team) => (
            <Press
              key={team.team_id}
              href={teamPath(team.team_id)}
              style={styles.team}
              aria-label={`${team.team_name}, plats ${team.rank} i Sverige, ${points(team.weighted_points)} viktade poäng`}
            >
              <View style={bleed}>
                <RowScarf wool={team.colors} place={team.rank} name={team.team_name} value={points(team.weighted_points)} />
              </View>
              <Text style={text(15, 400, colors.muted)}>
                {[seriesName(team), team.season === latest ? newsOfTheYear(team) : `Säsongen ${team.season}`]
                  .filter(Boolean).join('. ')}
              </Text>
            </Press>
          ))}
        </View>
      )}

      <View style={css('text')}>
        {!!followed.length && <SectionTitle>Följ fler lag</SectionTitle>}
        <TeamSearch testID="my-team-search" />
      </View>

      {!!followed.length && <Updates followed={followed} />}

      <Card style={css('text')}>
        <SectionTitle>{user ? 'Ditt konto' : 'Konto'}</SectionTitle>
        <Paragraph>
          {user
            ? `Du är inloggad som ${user.name} (${user.email}).`
            : 'Med ett konto kommer dina lag med när du byter telefon eller dator.'}
        </Paragraph>
        {user
          ? <Button title="Logga ut" onPress={logout} style={styles.button} testID="logout-btn" />
          : <Button title="Logga in" href="/login" style={styles.button} testID="login-btn" />}
      </Card>

      {!isWeb && (
        <View>
          <SectionTitle>Mer</SectionTitle>
          {MORE.map(({ title, href }) => <TextLink key={title} title={title} href={href} />)}
          <Text style={text(14, 400, colors.muted)}>Version {Constants.expoConfig?.version}</Text>
        </View>
      )}
    </Page>
  );
}

/** Has something happened since last time? The apps can also tell by themselves. */
function Updates({ followed }: { followed: string[] }) {
  const { notificationsEnabled, toggleNotifications } = useNotifications();
  const [message, setMessage] = useState('');
  const [isWaiting, setIsWaiting] = useState(false);

  const check = async () => {
    setIsWaiting(true);
    try {
      setMessage((await checkForUpdates(followed)).join('\n') || 'Inget nytt sedan sist.');
    } catch (error) {
      setMessage(errorMessage(error));
    }
    setIsWaiting(false);
  };

  return (
    <View style={[styles.updates, css('text')]}>
      <SectionTitle>Har {followed.length > 1 ? 'lagen' : 'laget'} spelat?</SectionTitle>
      {canNotify && (
        <View style={styles.toggle}>
          <Text style={[text(16), styles.grow]}>Skicka en notis när det har hänt något</Text>
          <Switch
            value={notificationsEnabled}
            onValueChange={async () => setMessage((await toggleNotifications()) ?? '')}
            trackColor={{ true: colors.ink }}
            aria-label="Notiser"
            testID="toggle-notifications-btn"
          />
        </View>
      )}
      <Button
        title="Se vad som är nytt"
        onPress={check}
        disabled={isWaiting}
        style={styles.button}
        testID="check-updates-btn"
      />
      <Text style={text(16)} aria-live="polite" testID="updates">{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  top: { gap: 8 },
  teams: { gap: 20, marginTop: -16 },
  team: { gap: 6 },
  button: { alignSelf: 'flex-start' },
  updates: { gap: 10 },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48 },
  grow: { flex: 1 },
});
