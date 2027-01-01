import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { LiveShirt, type ShirtLook } from '../components/LiveShirt';
import { notify } from '../components/Notice';
import { Page } from '../components/Page';
import { Button, TextLink } from '../components/Press';
import { Heading, Intro, Title } from '../components/Texts';
import { GREY_WALL, Wall } from '../components/Wall';
import { useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { errorMessage } from '../lib/errors';
import { goBack, useChoice } from '../lib/navigation';
import type { Team } from '../lib/teams';
import { colors, css, text } from '../lib/theme';

const LONGEST_NAME = 40;

/** The last of the names goes on the back of the shirt */
const lastName = (name: string) => name.trim().split(/\s+/).pop();

export default function LoginScreen() {
  const { user, followed, canRegister, login, register, logout } = useAuth();
  const [isNewChosen, setIsNew] = useChoice('nytt');
  const isNew = !!isNewChosen && canRegister;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [isWaiting, setIsWaiting] = useState(false);
  const [problem, setProblem] = useState('');
  // The shirt is in the colours of the team that the visitor follows
  const team = useApi<{ teams: (Team & { look: ShirtLook })[] }>(
    '/teams', { ids: followed.join(',') }, { enabled: !!followed.length }
  ).data?.teams[0];

  if (user) {
    return (
      <Page title="Min profil" description="Ditt konto på Fotbollsliv." isHidden>
        <Title>{user.name}</Title>
        <Intro>{user.email}</Intro>
        <TextLink title={`Du följer ${followed.length} lag`} href="/mitt-lag" style={styles.teams} />
        <Button title="Logga ut" kind="light" onPress={logout} style={styles.logout} testID="logout-btn" />
      </Page>
    );
  }

  const why = canRegister
    ? 'Med ett konto kommer dina lag med när du byter telefon eller dator.'
    : 'Just nu går det inte att skapa nya konton. Du kan följa dina lag ändå, under Mitt lag.';

  const submit = async () => {
    if (!email || !password || (isNew && !name.trim())) return setProblem('Fyll i alla fält.');
    setIsWaiting(true);
    setProblem('');
    try {
      if (isNew) {
        await register(email, password, name.trim());
        notify('Kontot är skapat. Nu kan du logga in.');
        setIsNew(undefined);
        setPassword('');
      } else {
        await login(email, password);
        goBack();
      }
    } catch (error) {
      setProblem(errorMessage(error));
    }
    setIsWaiting(false);
  };

  return (
    <Page title={isNew ? 'Nytt konto' : 'Logga in'} description="Logga in på Fotbollsliv, så kommer dina lag med dig." isFull isStill isHidden>
      <View style={css('login')}>
        <Wall of={team ?? GREY_WALL} isTop style={[styles.wall, css('login-wall')]}>
          <LiveShirt
            key={isNew ? 'yours' : 'own'}
            look={team?.look}
            name={isNew ? lastName(name) || 'Ditt namn' : 'Fotbollsliv'}
            standIn={isNew ? 'yours' : 'own'}
            label={isNew ? 'Tröja med ditt namn och nummer 12' : 'Tröja med Fotbollsliv och nummer 12 på ryggen'}
            style={[styles.shirt, css('login-shirt')]}
          />
        </Wall>
        <View style={[styles.form, css('login-form')]}>
          <Heading level={1} size={44} style={css('login-title')}>{isNew ? 'Nytt konto' : 'Logga in'}</Heading>
          <Intro>{isNew ? 'Skriv ditt namn, så får du en egen tröja. Nummer 12 är publikens.' : why}</Intro>
          {isNew && (
            <Field label="Namn" value={name} onChangeText={setName} autoComplete="name" maxLength={LONGEST_NAME} testID="name-input" />
          )}
          <Field
            label="E-post"
            value={email}
            onChangeText={setEmail}
            autoComplete="email"
            inputMode="email"
            autoCapitalize="none"
            testID="email-input"
          />
          <Field
            label="Lösenord"
            hint={isNew ? 'Minst åtta tecken.' : undefined}
            value={password}
            onChangeText={setPassword}
            autoComplete={isNew ? 'new-password' : 'current-password'}
            secureTextEntry
            onSubmitEditing={submit}
            testID="password-input"
          />
          <Text role="alert" style={[text(16, 650, colors.down), !!problem && styles.problem]} testID="login-message">{problem}</Text>
          <View style={[styles.buttons, css('actions')]}>
            <Button
              title={isNew ? 'Skapa konto' : 'Logga in'}
              onPress={submit}
              isWaiting={isWaiting}
              style={styles.grow}
              testID="submit-btn"
            />
            {canRegister && (
              <Button
                title={isNew ? 'Jag har redan ett konto' : 'Nytt konto'}
                kind="light"
                onPress={() => {
                  setIsNew(isNew ? undefined : '1');
                  setProblem('');
                }}
                style={styles.grow}
                testID={isNew ? 'login-tab' : 'register-tab'}
              />
            )}
          </View>
        </View>
      </View>
    </Page>
  );
}

function Field({ label, hint, ...props }: TextInputProps & { label: string; hint?: string }) {
  return (
    <View style={styles.field}>
      <Text style={text(16, 650)} aria-hidden>{label}</Text>
      <TextInput style={[text(17), styles.input, css('form-field')]} aria-label={hint ? `${label}. ${hint}` : label} {...props} />
      {hint && <Text style={text(14, 400, colors.muted)} aria-hidden>{hint}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  teams: { marginTop: 8 },
  logout: { alignSelf: 'flex-start', marginTop: 8 },
  wall: { height: 330 },
  shirt: { position: 'absolute', left: '50%', top: 62, width: 300, transform: [{ translateX: '-50%' }] },
  form: { paddingTop: 26, paddingHorizontal: 20 },
  field: { gap: 6, marginTop: 16 },
  input: { height: 52, paddingHorizontal: 16, borderWidth: 2, borderColor: colors.edge, borderRadius: 14 },
  problem: { marginTop: 14 },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 18 },
  grow: { flexGrow: 1 },
});
