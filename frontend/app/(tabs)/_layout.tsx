import { Tabs } from 'expo-router';
import React from 'react';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon, type IconName } from '../../components/Icon';
import { colors, text } from '../../lib/theme';

const TABS: [string, string, IconName][] = [
  ['index', 'Hem', 'home'],
  ['tabell', 'Tabell', 'table'],
  ['skytteliga', 'Skyttar', 'ball'],
  ['nyheter', 'Nyheter', 'news'],
  ['mitt-lag', 'Mitt lag', 'heart'],
];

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
        tabBarLabelStyle: { fontFamily: text(12, 600).fontFamily, fontSize: 12 },
      }}
    >
      {TABS.map(([name, title, icon]) => (
        <Tabs.Screen key={name} name={name} options={{ title, tabBarIcon: ({ color }) => <Icon name={icon} color={color} /> }} />
      ))}
    </Tabs>
  );
}
