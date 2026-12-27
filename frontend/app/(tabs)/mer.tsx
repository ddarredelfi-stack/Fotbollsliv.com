import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Linking,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import axios from 'axios';
import { useAuth } from '../../lib/auth';
import { API_BASE } from '../../lib/config';
import { errorMessage } from '../../lib/errors';
import { useNotifications } from '../../lib/notifications';

export default function MerScreen() {
  const { user, logout } = useAuth();
  const { notificationsEnabled, toggleNotifications, checkForUpdates } = useNotifications();
  const [pushProblem, setPushProblem] = useState<string>();
  const [updateResult, setUpdateResult] = useState<string>();

  const { data: statsData } = useQuery({
    queryKey: ['stats', undefined],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/stats`);
      return response.data;
    },
  });

  const openLink = (url: string) => {
    Linking.openURL(url);
  };

  const onCheckUpdates = async () => {
    setUpdateResult('Kollar...');
    try {
      const updates = await checkForUpdates();
      setUpdateResult(updates.map((update) => update.body).join('\n') || 'Inga nya matcher just nu');
    } catch (error) {
      setUpdateResult(errorMessage(error));
    }
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.logoContainer}>
            <Ionicons name="football" size={32} color="#ffc107" />
          </View>
          <Text style={styles.headerTitle}>Fotbollsliv.com</Text>
          <Text style={styles.headerSubtitle}>Sveriges nationella super-maratontabell</Text>
        </View>

        {/* Menu Items */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Navigering</Text>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.navigate('/(tabs)/tabell')}
          >
            <View style={styles.menuIcon}>
              <Ionicons name="trophy" size={20} color="#ffc107" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Tabell</Text>
              <Text style={styles.menuSubtext}>Super-maratontabellen</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.navigate('/(tabs)/skytteliga')}
          >
            <View style={styles.menuIcon}>
              <Ionicons name="football" size={20} color="#10b981" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Skytteliga</Text>
              <Text style={styles.menuSubtext}>Topp målskyttar</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.navigate('/(tabs)/nyheter')}
          >
            <View style={styles.menuIcon}>
              <Ionicons name="newspaper" size={20} color="#3b82f6" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Nyheter</Text>
              <Text style={styles.menuSubtext}>Senaste från svensk fotboll</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.push('/jamfor')}
            testID="compare-teams-menu-btn"
          >
            <View style={[styles.menuIcon, { backgroundColor: '#1e3a5f' }]}>
              <Ionicons name="swap-horizontal" size={20} color="#ffc107" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Jämför lag</Text>
              <Text style={styles.menuSubtext}>Jämför statistik mellan två lag</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
        </View>

        {/* Info Section */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Information</Text>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.push('/om')}
            testID="about-menu-btn"
          >
            <View style={styles.menuIcon}>
              <Ionicons name="information-circle" size={20} color="#8b5cf6" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Om oss</Text>
              <Text style={styles.menuSubtext}>Lär känna Fotbollsliv</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.push('/blogg')}
            testID="blog-menu-btn"
          >
            <View style={styles.menuIcon}>
              <Ionicons name="document-text" size={20} color="#f59e0b" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Blogg</Text>
              <Text style={styles.menuSubtext}>Artiklar och analyser</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => router.push('/kontakt')}
            testID="contact-menu-btn"
          >
            <View style={styles.menuIcon}>
              <Ionicons name="mail" size={20} color="#06b6d4" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Kontakt</Text>
              <Text style={styles.menuSubtext}>Hör av dig till oss</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#6b7280" />
          </TouchableOpacity>
        </View>

        {/* Account Section */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Konto</Text>
          
          {user ? (
            <>
              <TouchableOpacity 
                style={styles.menuItem}
                onPress={() => router.push('/login')}
                testID="profile-menu-btn"
              >
                <View style={[styles.menuIcon, { backgroundColor: '#1e3a5f' }]}>
                  <Text style={{ color: '#ffc107', fontWeight: 'bold', fontSize: 16 }}>
                    {user.name?.[0]?.toUpperCase() || '?'}
                  </Text>
                </View>
                <View style={styles.menuContent}>
                  <Text style={styles.menuText}>{user.name}</Text>
                  <Text style={styles.menuSubtext}>{user.email}</Text>
                </View>
                <Ionicons name="chevron-forward" size={20} color="#6b7280" />
              </TouchableOpacity>

              {user.followed_teams?.length > 0 && (
                <View style={styles.menuItem}>
                  <View style={[styles.menuIcon, { backgroundColor: '#1e293b' }]}>
                    <Ionicons name="heart" size={20} color="#ef4444" />
                  </View>
                  <View style={styles.menuContent}>
                    <Text style={styles.menuText}>Följda lag</Text>
                    <Text style={styles.menuSubtext}>Du följer {user.followed_teams.length} lag</Text>
                  </View>
                </View>
              )}

              <TouchableOpacity 
                style={[styles.menuItem, { borderColor: '#7f1d1d' }]}
                onPress={async () => { await logout(); }}
                testID="logout-menu-btn"
              >
                <View style={[styles.menuIcon, { backgroundColor: '#1f1215' }]}>
                  <Ionicons name="log-out-outline" size={20} color="#ef4444" />
                </View>
                <View style={styles.menuContent}>
                  <Text style={[styles.menuText, { color: '#ef4444' }]}>Logga ut</Text>
                  <Text style={styles.menuSubtext}>Avsluta sessionen</Text>
                </View>
              </TouchableOpacity>
            </>
          ) : (
            <TouchableOpacity 
              style={styles.menuItem}
              onPress={() => router.push('/login')}
              testID="login-menu-btn"
            >
              <View style={[styles.menuIcon, { backgroundColor: '#1e3a5f' }]}>
                <Ionicons name="person" size={20} color="#ffc107" />
              </View>
              <View style={styles.menuContent}>
                <Text style={styles.menuText}>Logga in / Registrera</Text>
                <Text style={styles.menuSubtext}>Hantera ditt konto</Text>
              </View>
              <Ionicons name="chevron-forward" size={20} color="#6b7280" />
            </TouchableOpacity>
          )}
        </View>

        {/* Notification Section */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Notiser</Text>
          
          <TouchableOpacity
            style={styles.menuItem}
            onPress={async () => setPushProblem(await toggleNotifications())}
            testID="toggle-notifications-btn"
          >
            <View style={[styles.menuIcon, { backgroundColor: notificationsEnabled ? '#065f46' : '#1e293b' }]}>
              <Ionicons
                name={notificationsEnabled ? 'notifications' : 'notifications-off-outline'}
                size={20}
                color={notificationsEnabled ? '#10b981' : '#6b7280'}
              />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Push-notiser</Text>
              <Text style={styles.menuSubtext}>
                {pushProblem || (notificationsEnabled ? 'Aktiverat — du får notiser om dina lag' : 'Avaktiverat — aktivera för att bevaka lag')}
              </Text>
            </View>
            <View style={[styles.toggleDot, notificationsEnabled && styles.toggleDotActive]} />
          </TouchableOpacity>

          {user && user.followed_teams?.length > 0 && (
            <TouchableOpacity
              style={styles.menuItem}
              onPress={onCheckUpdates}
              testID="check-updates-btn"
            >
              <View style={[styles.menuIcon, { backgroundColor: '#1e293b' }]}>
                <Ionicons name="refresh" size={20} color="#ffc107" />
              </View>
              <View style={styles.menuContent}>
                <Text style={styles.menuText}>Kolla uppdateringar</Text>
                <Text style={styles.menuSubtext}>{updateResult || `Har dina ${user.followed_teams.length} följda lag spelat?`}</Text>
              </View>
            </TouchableOpacity>
          )}

          {!user && (
            <View style={[styles.menuItem, { opacity: 0.6 }]}>
              <View style={[styles.menuIcon, { backgroundColor: '#1e293b' }]}>
                <Ionicons name="information-circle-outline" size={20} color="#6b7280" />
              </View>
              <View style={styles.menuContent}>
                <Text style={[styles.menuText, { color: '#6b7280' }]}>Logga in och följ lag</Text>
                <Text style={styles.menuSubtext}>för att få notiser om matcher</Text>
              </View>
            </View>
          )}
        </View>

        {/* Advertise Section */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Företag</Text>
          
          <TouchableOpacity 
            style={[styles.menuItem, styles.advertiseItem]}
            onPress={() => router.push('/kontakt')}
            testID="advertise-menu-btn"
          >
            <View style={[styles.menuIcon, styles.advertiseIcon]}>
              <Ionicons name="megaphone" size={20} color="#0a1628" />
            </View>
            <View style={styles.menuContent}>
              <Text style={[styles.menuText, styles.advertiseText]}>Annonsera</Text>
              <Text style={styles.menuSubtext}>Nå svensk fotbolls engagerade publik</Text>
            </View>
            <Ionicons name="chevron-forward" size={20} color="#ffc107" />
          </TouchableOpacity>
        </View>

        {/* External Links */}
        <View style={styles.menuSection}>
          <Text style={styles.sectionTitle}>Externa länkar</Text>
          
          <TouchableOpacity 
            style={styles.menuItem}
            onPress={() => openLink('https://www.fotbollsliv.com')}
          >
            <View style={styles.menuIcon}>
              <Ionicons name="globe" size={20} color="#10b981" />
            </View>
            <View style={styles.menuContent}>
              <Text style={styles.menuText}>Fotbollsliv.com</Text>
              <Text style={styles.menuSubtext}>Öppna hemsidan</Text>
            </View>
            <Ionicons name="open-outline" size={20} color="#6b7280" />
          </TouchableOpacity>
        </View>

        {/* Stats Summary */}
        {statsData && (
          <View style={styles.statsSection}>
            <View style={styles.statCard}>
              <Text style={styles.statNumber}>{statsData.total_teams.toLocaleString('sv-SE')}</Text>
              <Text style={styles.statLabel}>Lag</Text>
            </View>
            <View style={styles.statCard}>
              <Text style={styles.statNumber}>{statsData.divisions}</Text>
              <Text style={styles.statLabel}>Divisioner</Text>
            </View>
            <View style={styles.statCard}>
              <Text style={styles.statNumber}>{statsData.total_goals.toLocaleString('sv-SE')}</Text>
              <Text style={styles.statLabel}>Mål</Text>
            </View>
          </View>
        )}

        {/* Footer */}
        <View style={styles.footer}>
          <Text style={styles.footerText}>© Fotbollsliv.com</Text>
          <Text style={styles.footerSubtext}>Alla rättigheter förbehållna</Text>
          <Text style={styles.versionText}>App version 1.0.0</Text>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a1628',
  },
  scrollView: {
    flex: 1,
  },
  header: {
    alignItems: 'center',
    paddingVertical: 32,
    paddingHorizontal: 16,
  },
  logoContainer: {
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 12,
  },
  headerTitle: {
    color: '#ffffff',
    fontSize: 22,
    fontWeight: 'bold',
    marginBottom: 4,
  },
  headerSubtitle: {
    color: '#9ca3af',
    fontSize: 13,
  },
  menuSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  sectionTitle: {
    color: '#9ca3af',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 12,
    marginLeft: 4,
    textTransform: 'uppercase',
    letterSpacing: 1,
  },
  menuItem: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 14,
    marginBottom: 8,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  advertiseItem: {
    borderColor: '#ffc107',
    backgroundColor: '#1e3a5f',
  },
  menuIcon: {
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: '#1e293b',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 14,
  },
  advertiseIcon: {
    backgroundColor: '#ffc107',
  },
  menuContent: {
    flex: 1,
  },
  menuText: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600',
  },
  advertiseText: {
    color: '#ffc107',
  },
  menuSubtext: {
    color: '#6b7280',
    fontSize: 12,
    marginTop: 2,
  },
  statsSection: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    gap: 10,
    marginBottom: 24,
  },
  statCard: {
    flex: 1,
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  statNumber: {
    color: '#ffc107',
    fontSize: 22,
    fontWeight: 'bold',
  },
  statLabel: {
    color: '#9ca3af',
    fontSize: 11,
    marginTop: 4,
  },
  footer: {
    alignItems: 'center',
    paddingVertical: 24,
    paddingHorizontal: 16,
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
  },
  footerText: {
    color: '#ffffff',
    fontSize: 13,
    fontWeight: '600',
  },
  footerSubtext: {
    color: '#6b7280',
    fontSize: 11,
    marginTop: 4,
  },
  versionText: {
    color: '#4b5563',
    fontSize: 10,
    marginTop: 8,
  },
  toggleDot: {
    width: 36,
    height: 20,
    borderRadius: 10,
    backgroundColor: '#374151',
    justifyContent: 'center',
    paddingHorizontal: 2,
  },
  toggleDotActive: {
    backgroundColor: '#065f46',
  },
});
