import React from 'react';
import { Platform, StyleSheet, Text, View, type StyleProp, type TextStyle } from 'react-native';
import { colors, css, heading, text, vw } from '../lib/theme';
import { TextLink } from './Press';

const isWeb = Platform.OS === 'web';

type Content = { children: React.ReactNode; style?: StyleProp<TextStyle> };

/** A heading in any size. The level is for those who listen to the page: 1 is the page, and 3 is a part of a part. */
export function Heading({ level, size, color, children, style }: Content & { level: number; size: number; color?: string }) {
  return (
    <Text role="heading" {...{ 'aria-level': level }} style={[heading(size, color), css('balance'), style]}>
      {children}
    </Text>
  );
}

/** The name of the page. There is one on every page. It is smaller on a narrow phone, so that a long word has room. */
export function Title({ children, style }: Content) {
  return <Heading level={1} size={vw(12.9, 51)} style={[css('title'), style]}>{children}</Heading>;
}

/** Above a part of the page, with a link to more of the same, and a line about what it is */
export function SectionTitle({ children, link, about }: {
  children: React.ReactNode; link?: { title: string; href: string }; about?: string;
}) {
  return (
    <>
      <View style={styles.section}>
        <Heading level={2} size={33} style={css('section-title')}>{children}</Heading>
        {link && <TextLink {...link} style={styles.link} />}
      </View>
      {about && <Text style={[text(16, 400, colors.muted, 1.5), styles.about]}>{about}</Text>}
    </>
  );
}

/** What the page is about, under its name */
export function Intro({ children, style }: Content) {
  return <Text style={[text(17, 400, colors.muted, 1.5), styles.intro, css('intro'), style]}>{children}</Text>;
}

export function Paragraph({ children, style }: Content) {
  return (
    <Text role={'paragraph' as 'none'} style={[text(17, 400, colors.ink, 1.55), styles.paragraph, css('paragraph'), style]}>
      {children}
    </Text>
  );
}

/** Only for those who listen to the page. In the apps a whole row has one label instead. What `isLive` is read out loud as
 * soon as it changes. */
export function Spoken({ children, isLive }: { children?: React.ReactNode; isLive?: boolean }) {
  return isWeb ? <span className="spoken" role={isLive ? 'status' : undefined}>{children}</span> : null;
}

const styles = StyleSheet.create({
  section: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', gap: 16, marginBottom: 6 },
  link: { marginVertical: -10, alignSelf: 'baseline' },
  about: { marginTop: 4, marginBottom: 10, maxWidth: 580 },
  intro: { marginTop: 12, maxWidth: 600 },
  paragraph: { marginTop: 12 },
});
