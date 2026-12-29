import { router, type Href } from 'expo-router';
import React from 'react';
import {
  Linking, Platform, Pressable, StyleSheet, Text, View, type GestureResponderEvent, type PressableProps, type StyleProp,
  type ViewStyle,
} from 'react-native';
import { colors, css, text } from '../lib/theme';
import { Icon, type IconName } from './Icon';

export interface PressProps extends Omit<PressableProps, 'style' | 'onPress'> {
  href?: string;
  /** What kind of a link it is to another site, for the search engines: "sponsored" for an ad */
  rel?: string;
  /** For something that can be on or off, or one of several to choose between */
  isOn?: boolean;
  /** It is doing what it was asked to, and does not listen until that is done. A disabled button would lose its focus. */
  isWaiting?: boolean;
  onPress?: () => void;
  style?: StyleProp<ViewStyle>;
}

/** A link if it has an address, and a button if not. In a browser it is a real <a> or <button>. */
export function Press({ href, rel = '', isOn, isWaiting, onPress, style, ...props }: PressProps) {
  const isOutside = !!href && !href.startsWith('/');
  const isWeb = Platform.OS === 'web';

  const press = (event: GestureResponderEvent) => {
    if (isWaiting) return;
    onPress?.();
    if (!href) return;
    const { metaKey, ctrlKey, shiftKey } = event as unknown as MouseEvent;
    // A browser opens other sites by itself, and also new tabs and windows
    if (isWeb && (isOutside || metaKey || ctrlKey || shiftKey)) return;
    event.preventDefault();
    if (isOutside) Linking.openURL(href);
    else router.push(href as Href);
  };

  return (
    <Pressable
      role={href ? 'link' : 'button'}
      onPress={press}
      style={({ pressed }) => [style, pressed && styles.pressed]}
      {...(isWeb && href && { href, hrefAttrs: isOutside ? { target: '_blank', rel: `noopener ${rel}`.trim() } : undefined })}
      {...{ [isWeb ? 'aria-pressed' : 'aria-selected']: isOn }}
      aria-busy={isWaiting}
      {...props}
    />
  );
}

/** Dark for what most people want to do, light for the rest, and white on a wall */
const KINDS = {
  dark: { background: colors.ink, text: colors.white },
  light: { background: colors.surface, text: colors.ink },
  white: { background: colors.white, text: colors.ink },
};

type Kind = keyof typeof KINDS;

export function Button({ title, kind = 'dark', icon, style, ...props }: PressProps & {
  title: string; kind?: Kind; icon?: IconName;
}) {
  const color = props.disabled ? colors.muted : KINDS[kind].text;
  return (
    <Press style={[styles.button, look[props.disabled ? 'light' : kind], !props.disabled && css(`${kind}-button`), style]} {...props}>
      {(icon || props.isOn) && <Icon name={icon ?? 'tick'} color={color} weight={icon ? 2.3 : 3} />}
      <Text style={text(16, 700, color, 1.2)}>{title}</Text>
    </Press>
  );
}

/** Something that looks like a button, where all of the wall behind it is the link */
export function ButtonLook({ title }: { title: string }) {
  return (
    <View style={[styles.button, look.white, styles.left]}>
      <Text style={text(16, 700, colors.ink, 1.2)}>{title}</Text>
    </View>
  );
}

export function RoundButton({ icon, kind = 'light', style, ...props }: PressProps & {
  icon: IconName; kind?: Kind; 'aria-label': string;
}) {
  return (
    <Press style={[styles.round, look[kind], css(`${kind}-button`), props.disabled && styles.faint, style]} {...props}>
      <Icon name={icon} color={KINDS[kind].text} weight={2.8} />
    </Press>
  );
}

/** A link in the text of a page */
export function TextLink({ title, style, ...props }: PressProps & { title: string }) {
  return (
    <Press style={[styles.link, style]} {...props}>
      <Text style={[text(16, 650), styles.underlined]}>{title}</Text>
    </Press>
  );
}

/** A link in the middle of a sentence */
export function InlineLink({ href, children }: { href: string; children: string }) {
  const isWeb = Platform.OS === 'web';
  const isOutside = !href.startsWith('/');
  return (
    <Text
      role="link"
      style={styles.underlined}
      onPress={isWeb && isOutside ? undefined : (event) => {
        event.preventDefault();
        if (isOutside) Linking.openURL(href);
        else router.push(href as Href);
      }}
      {...(isWeb && { href, hrefAttrs: isOutside ? { target: '_blank', rel: 'noopener' } : undefined })}
    >
      {children}
    </Text>
  );
}

const look = StyleSheet.create({
  dark: { backgroundColor: KINDS.dark.background },
  light: { backgroundColor: KINDS.light.background },
  white: { backgroundColor: KINDS.white.background },
});

const styles = StyleSheet.create({
  pressed: { opacity: 0.6 },
  button: {
    minHeight: 46,
    paddingHorizontal: 20,
    paddingVertical: 6,
    borderRadius: 23,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  left: { alignSelf: 'flex-start' },
  round: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  faint: { opacity: 0.45 },
  // Tall enough for a finger
  link: { alignSelf: 'flex-start', minHeight: 44, justifyContent: 'center' },
  underlined: { textDecorationLine: 'underline' },
});
