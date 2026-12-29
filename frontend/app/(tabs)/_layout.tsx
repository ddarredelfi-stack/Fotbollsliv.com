import { Tabs } from 'expo-router';
import React from 'react';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon } from '../../components/Icon';
import { MENU } from '../../lib/navigation';
import { colors, text } from '../../lib/theme';

/** The menu at the bottom of the apps. The site has one of its own, in components/Frame.web.tsx. */
export default function TabLayout() {
  const { bottom } = useSafeAreaInsets();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.ink,
        tabBarInactiveTintColor: colors.muted,
        // Without a height it is a little too low for our letters
        tabBarStyle: { height: 56 + bottom, backgroundColor: colors.white, borderTopColor: colors.line },
        tabBarLabelStyle: { fontFamily: text(12, 650).fontFamily, fontSize: 12 },
      }}
    >
      {MENU.map(({ href, title, icon }) => icon && (
        <Tabs.Screen
          key={href}
          name={href.slice(1) || 'index'}
          options={{ title, tabBarIcon: ({ color }) => <Icon name={icon} size={23} color={color} /> }}
        />
      ))}
    </Tabs>
  );
}
