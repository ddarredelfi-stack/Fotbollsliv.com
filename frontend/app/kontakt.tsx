import React from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, Linking } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';

export default function KontaktScreen() {
  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={() => router.back()} data-testid="contact-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Kontakt</Text>
        </View>

        {/* Main Contact */}
        <View style={styles.card}>
          <View style={styles.iconCircle}>
            <Ionicons name="mail" size={28} color="#ffc107" />
          </View>
          <Text style={styles.cardTitle}>Hör av dig!</Text>
          <Text style={styles.cardDesc}>
            Saknas ditt lag? Hittat ett fel? Eller har du förslag på förbättringar? Vi vill gärna höra från dig.
          </Text>
          <TouchableOpacity
            style={styles.emailButton}
            onPress={() => Linking.openURL('mailto:kontakt@fotbollsliv.com')}
            data-testid="contact-email-btn"
          >
            <Ionicons name="mail-outline" size={16} color="#0a1628" />
            <Text style={styles.emailButtonText}>kontakt@fotbollsliv.com</Text>
          </TouchableOpacity>
        </View>

        {/* Social Media */}
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Följ oss</Text>

          <TouchableOpacity
            style={styles.socialRow}
            onPress={() => Linking.openURL('https://www.instagram.com/fotbollsliv.com_/')}
            data-testid="contact-instagram"
          >
            <View style={[styles.socialIcon, { backgroundColor: '#e4405f20' }]}>
              <Ionicons name="logo-instagram" size={20} color="#e4405f" />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.socialName}>Instagram</Text>
              <Text style={styles.socialHandle}>@fotbollsliv.com_</Text>
            </View>
            <Ionicons name="open-outline" size={16} color="#6b7280" />
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.socialRow}
            onPress={() => Linking.openURL('https://www.facebook.com/profile.php?id=61588288235618')}
            data-testid="contact-facebook"
          >
            <View style={[styles.socialIcon, { backgroundColor: '#1877f220' }]}>
              <Ionicons name="logo-facebook" size={20} color="#1877f2" />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.socialName}>Facebook</Text>
              <Text style={styles.socialHandle}>Fotbollsliv</Text>
            </View>
            <Ionicons name="open-outline" size={16} color="#6b7280" />
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.socialRow}
            onPress={() => Linking.openURL('https://twitter.com/Fotbollslivcom')}
            data-testid="contact-twitter"
          >
            <View style={[styles.socialIcon, { backgroundColor: '#1da1f220' }]}>
              <Ionicons name="logo-twitter" size={20} color="#1da1f2" />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.socialName}>X (Twitter)</Text>
              <Text style={styles.socialHandle}>@Fotbollslivcom</Text>
            </View>
            <Ionicons name="open-outline" size={16} color="#6b7280" />
          </TouchableOpacity>
        </View>

        {/* Website */}
        <TouchableOpacity
          style={styles.websiteCard}
          onPress={() => Linking.openURL('https://www.fotbollsliv.com')}
          data-testid="contact-website"
        >
          <Ionicons name="globe-outline" size={20} color="#ffc107" />
          <Text style={styles.websiteText}>www.fotbollsliv.com</Text>
          <Ionicons name="open-outline" size={14} color="#6b7280" />
        </TouchableOpacity>

        <View style={{ height: 40 }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a1628' },
  scrollView: { flex: 1 },
  header: {
    flexDirection: 'row', alignItems: 'center', gap: 14,
    paddingHorizontal: 16, paddingTop: 16, paddingBottom: 12,
  },
  backButton: {
    width: 40, height: 40, borderRadius: 10,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  card: {
    marginHorizontal: 16, marginBottom: 16,
    backgroundColor: '#0f172a', borderRadius: 14, padding: 20,
    borderWidth: 1, borderColor: '#1e3a5f', alignItems: 'center',
  },
  iconCircle: {
    width: 56, height: 56, borderRadius: 28,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
    marginBottom: 14,
  },
  cardTitle: { color: '#fff', fontSize: 18, fontWeight: 'bold', marginBottom: 8 },
  cardDesc: { color: '#9ca3af', fontSize: 14, lineHeight: 21, textAlign: 'center', marginBottom: 16 },
  emailButton: {
    flexDirection: 'row', alignItems: 'center', gap: 8,
    backgroundColor: '#ffc107', paddingHorizontal: 20, paddingVertical: 12, borderRadius: 10,
  },
  emailButtonText: { color: '#0a1628', fontSize: 14, fontWeight: '700' },
  sectionTitle: { color: '#ffc107', fontSize: 15, fontWeight: 'bold', marginBottom: 14, alignSelf: 'flex-start' },
  socialRow: {
    flexDirection: 'row', alignItems: 'center', gap: 12,
    paddingVertical: 12, borderBottomWidth: 1, borderColor: '#1e293b', width: '100%',
  },
  socialIcon: {
    width: 40, height: 40, borderRadius: 10,
    alignItems: 'center', justifyContent: 'center',
  },
  socialName: { color: '#fff', fontSize: 14, fontWeight: '600' },
  socialHandle: { color: '#6b7280', fontSize: 12 },
  websiteCard: {
    flexDirection: 'row', alignItems: 'center', gap: 10,
    marginHorizontal: 16, marginBottom: 16,
    backgroundColor: '#0f172a', borderRadius: 12, padding: 16,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  websiteText: { color: '#d1d5db', fontSize: 14, flex: 1 },
});
