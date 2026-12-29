import React from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { Columns, Part } from '../components/Layout';
import { Page } from '../components/Page';
import { Press } from '../components/Press';
import { Intro, Paragraph, SectionTitle, Title } from '../components/Texts';
import { CHANNELS, EMAIL } from '../lib/navigation';
import { colors, css, heading, text, vw } from '../lib/theme';

const LINKS = [
  ...CHANNELS,
  ...(Platform.OS === 'web' ? [] : [{ title: 'Webben', name: 'www.fotbollsliv.com', href: 'https://www.fotbollsliv.com' }]),
];

export default function ContactScreen() {
  return (
    <Page
      title="Kontakta Fotbollsliv"
      description="Saknas ditt lag, har du hittat ett fel eller vill du annonsera? Så når du Fotbollsliv."
      isStill
    >
      <Title>Kontakt</Title>
      <Intro>Saknas ditt lag, har du hittat ett fel eller vill du annonsera? Skriv till oss.</Intro>
      <Press href={`mailto:${EMAIL}`} style={styles.link} testID="email-btn">
        <Text style={[heading(36, colors.ink, 1.1), styles.mail, css('mail')]}>{EMAIL}</Text>
      </Press>
      <Columns isEven>
        <Part>
          <SectionTitle>Följ oss</SectionTitle>
          {LINKS.map(({ title, name, href }) => (
            <Press key={title} href={href} style={styles.row}>
              <Text style={text(16, 700)}>{title}</Text>
              <Text style={[text(16, 400, colors.muted), css('hover')]}>{name}</Text>
            </Press>
          ))}
        </Part>
        <Part>
          <View style={css('text')}>
            <SectionTitle>Annonsera</SectionTitle>
            <Paragraph>
              Annonser märks alltid med ordet Annons. Berätta vad du vill visa och när, så svarar vi med plats och pris.
            </Paragraph>
          </View>
        </Part>
      </Columns>
    </Page>
  );
}

const styles = StyleSheet.create({
  link: { alignSelf: 'flex-start', minHeight: 44, marginTop: 14, paddingVertical: 4 },
  mail: { fontSize: vw(8.4, 36), textDecorationLine: 'underline' },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
    minHeight: 64,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
});
