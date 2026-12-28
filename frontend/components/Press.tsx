import { router, type Href } from 'expo-router';
import React from 'react';
import {
  Linking, Platform, Pressable, StyleSheet, Text, type GestureResponderEvent, type PressableProps, type StyleProp,
  type ViewStyle,
} from 'react-native';
import { colors, text } from '../lib/theme';

interface PressProps extends Omit<PressableProps, 'style' | 'onPress'> {
  href?: string;
  /** What kind of a link it is to another site, for the search engines: "sponsored" for an ad */
  rel?: string;
  /** For something that can be on or off, or one of several to choose between */
  isOn?: boolean;
  onPress?: () => void;
  style?: StyleProp<ViewStyle>;
}

/** A link if it has an address, and a button if not. In a browser it is a real <a> or <button>. */
export function Press({ href, rel = '', isOn, onPress, style, ...props }: PressProps) {
  const isOutside = !!href && !href.startsWith('/');
  const isWeb = Platform.OS === 'web';

  const press = (event: GestureResponderEvent) => {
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
      {...props}
    />
  );
}

/** Black for what most people want to do, and otherwise only an outline */
export function Button({ title, filled, style, ...props }: PressProps & { title: string; filled?: boolean }) {
  return (
    <Press style={[styles.button, filled && styles.filled, props.disabled && styles.disabled, style]} {...props}>
      <Text style={text(16, 600, filled ? colors.white : colors.ink)}>{title}</Text>
    </Press>
  );
}

/** A link in the text of a page */
export function TextLink({ title, ...props }: PressProps & { title: string }) {
  return (
    <Press style={styles.link} {...props}>
      <Text style={[text(16, 600), styles.underlined]}>{title}</Text>
    </Press>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.6 },
  button: {
    minHeight: 48,
    paddingHorizontal: 20,
    paddingVertical: 8,
    borderRadius: 24,
    borderWidth: 2,
    borderColor: colors.ink,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filled: { backgroundColor: colors.ink },
  disabled: { opacity: 0.5 },
  // Tall enough for a finger
  link: { alignSelf: 'flex-start', minHeight: 44, justifyContent: 'center' },
  underlined: { textDecorationLine: 'underline' },
});
