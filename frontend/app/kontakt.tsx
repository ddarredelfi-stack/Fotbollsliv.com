import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { Icon } from '../components/Icon';
import { Page } from '../components/Page';
import { Button, Press } from '../components/Press';
import { Intro, SectionTitle, Title } from '../components/Texts';
import { colors, css, text } from '../lib/theme';

const LINKS = [
  ['Instagram', '@fotbollsliv.com_', 'https://www.instagram.com/fotbollsliv.com_/'],
  ['Facebook', 'Fotbollsliv', 'https://www.facebook.com/profile.php?id=61588288235618'],
  ['X', '@Fotbollslivcom', 'https://twitter.com/Fotbollslivcom'],
  ...(Platform.OS === 'web' ? [] : [['Webben', 'www.fotbollsliv.com', 'https://www.fotbollsliv.com']]),
];

export default function ContactScreen() {
  return (
    <Page
      title="Kontakta Fotbollsliv"
      description="Saknas ditt lag, har du hittat ett fel eller vill du annonsera? Så når du Fotbollsliv."
    >
      <View style={[styles.top, css('text')]}>
        <Title>Kontakt</Title>
        <Intro>Saknas ditt lag, har du hittat ett fel eller vill du annonsera? Skriv till oss.</Intro>
        <Button title="kontakt@fotbollsliv.com" filled href="mailto:kontakt@fotbollsliv.com" style={styles.mail} testID="email-btn" />
      </View>
      <View style={css('text')}>
        <SectionTitle>Följ oss</SectionTitle>
        {LINKS.map(([name, handle, url]) => (
          <Press key={name} href={url} style={styles.row}>
            <Text style={[text(16, 600), styles.name]}>{name}</Text>
            <Text style={[text(16, 400, colors.muted), styles.handle, css('hover')]}>{handle}</Text>
            <Icon name="external" size={18} color={colors.muted} />
          </Press>
        ))}
      </View>
    </Page>
  );
}

const styles = StyleSheet.create({
  top: { gap: 10 },
  mail: { alignSelf: 'flex-start', marginTop: 6 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 52,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  name: { width: 96 },
  handle: { flex: 1 },
});
