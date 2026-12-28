import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { Page } from '../components/Page';
import { Button, Press, TextLink } from '../components/Press';
import { Intro, Title } from '../components/Texts';
import { useAuth } from '../lib/auth';
import { errorMessage } from '../lib/errors';
import { goBack } from '../lib/navigation';
import { colors, css, text } from '../lib/theme';

export default function LoginScreen() {
  const { user, followed, login, register, logout } = useAuth();
  const [isNew, setIsNew] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [isWaiting, setIsWaiting] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError?: boolean }>();

  if (user) {
    return (
      <Page title="Min profil" description="Ditt konto på Fotbollsliv." isHidden>
        <View style={[styles.top, css('text')]}>
          <Title>{user.name}</Title>
          <Intro>{user.email}</Intro>
          <TextLink title={`Du följer ${followed.length} lag`} href="/mitt-lag" />
          <Button title="Logga ut" onPress={logout} style={styles.button} testID="logout-btn" />
        </View>
      </Page>
    );
  }

  const submit = async () => {
    if (!email || !password || (isNew && !name)) return setMessage({ text: 'Fyll i alla fält.', isError: true });
    setIsWaiting(true);
    setMessage(undefined);
    try {
      if (isNew) {
        await register(email, password, name);
        setMessage({ text: 'Kontot är skapat. Nu kan du logga in.' });
        setIsNew(false);
        setPassword('');
      } else {
        await login(email, password);
        goBack();
      }
    } catch (error) {
      setMessage({ text: errorMessage(error), isError: true });
    }
    setIsWaiting(false);
  };

  return (
    <Page title={isNew ? 'Skapa konto' : 'Logga in'} description="Logga in på Fotbollsliv, så kommer dina lag med dig." isHidden>
      <View style={[styles.top, css('text form')]}>
        <Title>{isNew ? 'Skapa konto' : 'Logga in'}</Title>
        <Intro>Med ett konto kommer dina lag med när du byter telefon eller dator.</Intro>
        <View style={styles.switch}>
          {[false, true].map((option) => (
            <Press
              key={`${option}`}
              style={[styles.half, option === isNew && styles.chosen]}
              onPress={() => {
                setIsNew(option);
                setMessage(undefined);
              }}
              isOn={option === isNew}
              testID={option ? 'register-tab' : 'login-tab'}
            >
              <Text style={text(15, option === isNew ? 600 : 400)}>{option ? 'Nytt konto' : 'Logga in'}</Text>
            </Press>
          ))}
        </View>
        {isNew && <Field label="Namn" value={name} onChangeText={setName} autoComplete="name" testID="name-input" />}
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
          value={password}
          onChangeText={setPassword}
          autoComplete={isNew ? 'new-password' : 'current-password'}
          secureTextEntry
          onSubmitEditing={submit}
          testID="password-input"
        />
        <Text style={text(16, 500, message?.isError ? colors.down : colors.up)} aria-live="polite" testID="login-message">
          {message?.text}
        </Text>
        <Button title={isNew ? 'Skapa konto' : 'Logga in'} filled onPress={submit} disabled={isWaiting} testID="submit-btn" />
      </View>
    </Page>
  );
}

function Field({ label, ...props }: TextInputProps & { label: string }) {
  return (
    <View style={styles.field}>
      <Text style={text(15, 600)}>{label}</Text>
      <TextInput style={[text(17), styles.input, css('field')]} aria-label={label} {...props} />
    </View>
  );
}

const styles = StyleSheet.create({
  top: { gap: 12 },
  button: { alignSelf: 'flex-start' },
  switch: { flexDirection: 'row', borderRadius: 12, padding: 3, backgroundColor: colors.surface },
  half: { flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 10 },
  chosen: { backgroundColor: colors.white },
  field: { gap: 6 },
  input: { height: 52, paddingHorizontal: 16, borderWidth: 2, borderColor: colors.ink, borderRadius: 14 },
});
