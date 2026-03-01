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
          <View>
            <Text style={styles.headerTitle}>Kontakt</Text>
            <Text style={styles.headerSub}>Hör av dig till oss</Text>
          </View>
        </View>

        {/* About section */}
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Om Fotbollsliv</Text>
          <Text style={styles.cardText}>
            Fotbollsliv.com är Sveriges mest heltäckande statistiksida för fotboll. Vi samlar resultat och statistik från alla divisioner — från Allsvenskan ned till Division 4.
          </Text>
          <Text style={styles.cardText}>
            Vår Super-Maratontabell ger en unik överblick över hela den svenska fotbollspyramiden, med viktade poäng som gör det möjligt att jämföra lag från olika divisioner.
          </Text>
        </View>

        {/* Contact info */}
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Kontaktinformation</Text>

          <TouchableOpacity
            style={styles.contactRow}
            onPress={() => Linking.openURL('mailto:info@fotbollsliv.com')}
            data-testid="contact-email"
          >
            <View style={styles.contactIcon}>
              <Ionicons name="mail" size={20} color="#ffc107" />
            </View>
            <View>
              <Text style={styles.contactLabel}>E-post</Text>
              <Text style={styles.contactValue}>info@fotbollsliv.com</Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.contactRow}
            onPress={() => Linking.openURL('https://www.fotbollsliv.com')}
            data-testid="contact-website"
          >
            <View style={styles.contactIcon}>
              <Ionicons name="globe" size={20} color="#3b82f6" />
            </View>
            <View>
              <Text style={styles.contactLabel}>Webbplats</Text>
              <Text style={styles.contactValue}>www.fotbollsliv.com</Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.contactRow}
            onPress={() => Linking.openURL('https://www.instagram.com/fotbollsliv')}
            data-testid="contact-instagram"
          >
            <View style={styles.contactIcon}>
              <Ionicons name="logo-instagram" size={20} color="#e4405f" />
            </View>
            <View>
              <Text style={styles.contactLabel}>Instagram</Text>
              <Text style={styles.contactValue}>@fotbollsliv</Text>
            </View>
          </TouchableOpacity>
        </View>

        {/* FAQ */}
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Vanliga frågor</Text>

          <View style={styles.faqItem}>
            <Text style={styles.faqQuestion}>Hur beräknas viktade poäng?</Text>
            <Text style={styles.faqAnswer}>
              Poäng multipliceras med en koefficient beroende på division: Allsvenskan 3.0x, Superettan 2.5x, Div 1 2.0x, Div 2 1.6x, Div 3 1.2x, Div 4 1.0x.
            </Text>
          </View>

          <View style={styles.faqItem}>
            <Text style={styles.faqQuestion}>Hur ofta uppdateras datan?</Text>
            <Text style={styles.faqAnswer}>
              Statistiken uppdateras löpande under säsongen allt eftersom matcher spelas.
            </Text>
          </View>

          <View style={styles.faqItem}>
            <Text style={styles.faqQuestion}>Vilka divisioner finns med?</Text>
            <Text style={styles.faqAnswer}>
              Samtliga sex nivåer i den svenska fotbollspyramiden: Allsvenskan, Superettan, Division 1, Division 2, Division 3 och Division 4.
            </Text>
          </View>
        </View>

        <View style={{ height: 40 }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a1628' },
  scrollView: { flex: 1 },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 20,
    gap: 14,
  },
  backButton: {
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  headerSub: { color: '#9ca3af', fontSize: 13 },
  card: {
    marginHorizontal: 16,
    marginBottom: 16,
    backgroundColor: '#0f172a',
    borderRadius: 14,
    padding: 20,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  cardTitle: {
    color: '#ffc107',
    fontSize: 16,
    fontWeight: 'bold',
    marginBottom: 12,
  },
  cardText: {
    color: '#d1d5db',
    fontSize: 14,
    lineHeight: 22,
    marginBottom: 10,
  },
  contactRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  contactIcon: {
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: '#1e293b',
    alignItems: 'center',
    justifyContent: 'center',
  },
  contactLabel: { color: '#9ca3af', fontSize: 11 },
  contactValue: { color: '#fff', fontSize: 14, fontWeight: '500' },
  faqItem: { marginBottom: 16 },
  faqQuestion: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
    marginBottom: 4,
  },
  faqAnswer: {
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 19,
  },
});
