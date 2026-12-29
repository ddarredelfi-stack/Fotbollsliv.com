import React, { useEffect, useRef } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { answer, follow, useConsent } from '../lib/consent';
import { colors, css, text } from '../lib/theme';
import { notify } from './Notice';
import { Button } from './Press';
import { Heading } from './Texts';

/** May we count the visits? The question comes on the first visit, and "Kakor" at the end of the page brings it back. */
export function Consent() {
  const consent = useConsent();
  const box = useRef<View>(null);
  const isAsked = consent === 'asking';

  useEffect(() => follow(consent), [consent]);
  useEffect(() => {
    // Not on the first visit: then somebody may already be reading or writing
    if (isAsked) box.current?.focus();
  }, [isAsked]);

  if (consent !== 'unknown' && !isAsked) return null;

  const say = (isYes: boolean) => {
    answer(isYes);
    notify('Du kan ändra dig längst ner på sidan, under Kakor.');
  };

  return (
    <View
      ref={box}
      role="dialog"
      aria-label="Får vi räkna besöken?"
      tabIndex={-1}
      style={[styles.box, css('consent')]}
      testID="consent"
    >
      <Heading level={2} size={28}>Får vi räkna besöken?</Heading>
      <Text style={text(16, 400, colors.ink, 1.5)}>
        Vi vill veta vilka lag och sidor som läses mest. Då sparas en kaka i din webbläsare. Säger du nej fungerar sajten
        precis som vanligt.
      </Text>
      <View style={styles.buttons}>
        <Button title="Nej tack" onPress={() => say(false)} style={styles.button} testID="consent-no" />
        <Button title="Ja, det går bra" onPress={() => say(true)} style={styles.button} testID="consent-yes" />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    gap: 8,
    paddingTop: 22,
    paddingHorizontal: 20,
    borderTopLeftRadius: 22,
    borderTopRightRadius: 22,
    backgroundColor: colors.white,
    boxShadow: '0 -12px 50px rgba(0, 0, 0, 0.3)',
  },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 10 },
  button: { flexGrow: 1, flexBasis: 130 },
});
