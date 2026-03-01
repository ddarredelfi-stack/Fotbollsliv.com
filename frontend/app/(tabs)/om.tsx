import React from 'react';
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
import { router } from 'expo-router';

export default function OmScreen() {
  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.headerLabel}>Sveriges fotbollsranking</Text>
          <Text style={styles.headerTitle}>Om Fotbollsliv</Text>
          <Text style={styles.headerSubtitle}>
            En unik super-maratontabell som rankar alla svenska herrfotbollsklubbar 
            i en gemensam tabell - oavsett division.
          </Text>
        </View>

        {/* Stats */}
        <View style={styles.statsRow}>
          <View style={styles.statItem}>
            <Text style={styles.statNumber}>656</Text>
            <Text style={styles.statLabel}>Lag</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statNumber}>4,798</Text>
            <Text style={styles.statLabel}>Matcher</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statNumber}>17,177</Text>
            <Text style={styles.statLabel}>Mål</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statNumber}>6</Text>
            <Text style={styles.statLabel}>Divisioner</Text>
          </View>
        </View>

        {/* Features */}
        <View style={styles.featuresSection}>
          <View style={styles.featureCard}>
            <Ionicons name="checkmark-circle" size={24} color="#10b981" />
            <View style={styles.featureContent}>
              <Text style={styles.featureTitle}>Riktig data</Text>
              <Text style={styles.featureDesc}>Endast verifierad statistik från officiella källor</Text>
            </View>
          </View>
          
          <View style={styles.featureCard}>
            <Ionicons name="calculator" size={24} color="#ffc107" />
            <View style={styles.featureContent}>
              <Text style={styles.featureTitle}>Viktade poäng</Text>
              <Text style={styles.featureDesc}>Rättvist system som belönar prestationer på alla nivåer</Text>
            </View>
          </View>
          
          <View style={styles.featureCard}>
            <Ionicons name="refresh" size={24} color="#3b82f6" />
            <View style={styles.featureContent}>
              <Text style={styles.featureTitle}>Dagliga uppdateringar</Text>
              <Text style={styles.featureDesc}>Automatisk uppdatering av resultat varje kväll</Text>
            </View>
          </View>
          
          <View style={styles.featureCard}>
            <Ionicons name="layers" size={24} color="#8b5cf6" />
            <View style={styles.featureContent}>
              <Text style={styles.featureTitle}>Alla divisioner</Text>
              <Text style={styles.featureDesc}>Från Allsvenskan till Division 4 - och fler kommer</Text>
            </View>
          </View>
        </View>

        {/* Vision Section */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Vår vision</Text>
          <View style={styles.contentCard}>
            <Text style={styles.contentText}>
              Fotbollsliv skapades för att ge <Text style={styles.highlight}>alla svenska fotbollsklubbar</Text> en 
              plats på kartan. Oavsett om du hejar på ett Allsvenskt storlag eller en lokal Division 3-klubb, 
              förtjänar ditt lag att synas.
            </Text>
            <Text style={[styles.contentText, { marginTop: 12 }]}>
              Vi tror att fotboll handlar om mer än bara toppen av pyramiden. Genom att samla alla lag i en 
              gemensam ranking skapar vi en unik överblick av svensk herrfotboll.
            </Text>
          </View>
        </View>

        {/* How it works */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Hur det fungerar</Text>
          <View style={styles.contentCard}>
            <Text style={styles.contentText}>
              Till skillnad från en vanlig serietabell tar vår maratontabell hänsyn till vilken division 
              laget spelar i genom ett <Text style={styles.highlight}>viktningssystem</Text>.
            </Text>
            <Text style={[styles.contentText, { marginTop: 12 }]}>
              Ett lag i Allsvenskan får lite mer poäng per vinst än ett lag i lägre divisioner - men 
              skillnaden är måttlig. Det innebär att ett framgångsrikt Division 3-lag kan klättra högre 
              än ett medelmåttigt Allsvenskt lag!
            </Text>
          </View>
        </View>

        {/* Points System */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Poängsystemet</Text>
          <View style={styles.contentCard}>
            <Text style={styles.contentText}>
              Poängsystemet bygger på den klassiska 3-1-0-modellen, multiplicerat med en divisionsfaktor:
            </Text>
            <View style={styles.formula}>
              <Text style={styles.formulaText}>
                Viktade Poäng = (Vinster × 3 + Oavgjorda × 1) × Multiplikator
              </Text>
            </View>
          </View>
        </View>

        {/* Multiplier Table */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Divisionsmultiplikatorer</Text>
          <View style={styles.tableCard}>
            <View style={styles.tableHeader}>
              <Text style={[styles.tableHeaderText, { width: 30 }]}>Nivå</Text>
              <Text style={[styles.tableHeaderText, { flex: 1 }]}>Division</Text>
              <Text style={[styles.tableHeaderText, { width: 50 }]}>Mult.</Text>
              <Text style={[styles.tableHeaderText, { width: 50 }]}>Vinst</Text>
              <Text style={[styles.tableHeaderText, { width: 50 }]}>Oavgj.</Text>
            </View>
            
            {[
              { level: 1, name: 'Allsvenskan', mult: '×3.0', win: '9.0', draw: '3.0' },
              { level: 2, name: 'Superettan', mult: '×2.5', win: '7.5', draw: '2.5' },
              { level: 3, name: 'Division 1', mult: '×2.0', win: '6.0', draw: '2.0' },
              { level: 4, name: 'Division 2', mult: '×1.6', win: '4.8', draw: '1.6' },
              { level: 5, name: 'Division 3', mult: '×1.3', win: '3.9', draw: '1.3' },
              { level: 6, name: 'Division 4', mult: '×1.0', win: '3.0', draw: '1.0' },
              { level: 7, name: 'Division 5', mult: '×0.8', win: '2.4', draw: '0.8' },
              { level: 8, name: 'Division 6', mult: '×0.6', win: '1.8', draw: '0.6' },
              { level: 9, name: 'Division 7', mult: '×0.4', win: '1.2', draw: '0.4' },
            ].map((row, index) => (
              <View key={index} style={styles.tableRow}>
                <Text style={[styles.tableCell, { width: 30 }]}>{row.level}</Text>
                <Text style={[styles.tableCell, { flex: 1 }]}>{row.name}</Text>
                <Text style={[styles.tableCell, styles.multCell, { width: 50 }]}>{row.mult}</Text>
                <Text style={[styles.tableCell, { width: 50 }]}>{row.win}</Text>
                <Text style={[styles.tableCell, { width: 50 }]}>{row.draw}</Text>
              </View>
            ))}
          </View>
          
          <View style={styles.exampleBox}>
            <Text style={styles.exampleTitle}>Exempel</Text>
            <Text style={styles.exampleText}>
              En vinst i Allsvenskan ger 9.0 viktade poäng (3 × 3.0) medan en vinst i Division 3 ger 
              3.9 VP (3 × 1.3). Systemet belönar spel på högre nivå, men lag i lägre divisioner kan 
              fortfarande nå höga placeringar genom många segrar.
            </Text>
          </View>
        </View>

        {/* Data Coverage */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Datatäckning 2026</Text>
          <View style={styles.contentCard}>
            <Text style={styles.contentText}>
              Vi samlar endast <Text style={styles.highlight}>verifierad data</Text> från officiella källor. 
              Databasen uppdateras automatiskt varje kväll kl 23:00.
            </Text>
            
            <Text style={styles.subheading}>Aktiva divisioner (2026)</Text>
            <View style={styles.divisionList}>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Allsvenskan</Text>
                <Text style={styles.divisionCount}>16 lag</Text>
              </View>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Superettan</Text>
                <Text style={styles.divisionCount}>16 lag</Text>
              </View>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Division 1 (Ettan)</Text>
                <Text style={styles.divisionCount}>32 lag</Text>
              </View>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Division 2</Text>
                <Text style={styles.divisionCount}>84 lag</Text>
              </View>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Division 3</Text>
                <Text style={styles.divisionCount}>144 lag</Text>
              </View>
              <View style={styles.divisionItem}>
                <Text style={styles.divisionName}>Division 4</Text>
                <Text style={styles.divisionCount}>220+ lag</Text>
              </View>
            </View>
            
            <View style={styles.totalRow}>
              <Text style={styles.totalLabel}>Totalt</Text>
              <Text style={styles.totalValue}>656+ lag</Text>
            </View>
          </View>
        </View>

        {/* Contact Section */}
        <View style={styles.contactSection}>
          <Text style={styles.contactTitle}>Har du frågor eller feedback?</Text>
          <Text style={styles.contactText}>
            Vi vill gärna höra från dig! Saknas ditt lag? Hittat ett fel? Eller har du förslag på förbättringar?
          </Text>
          
          <View style={styles.contactButtons}>
            <TouchableOpacity 
              style={styles.contactButton}
              onPress={() => Linking.openURL('https://www.fotbollsliv.com/kontakt')}
            >
              <Ionicons name="mail" size={18} color="#0a1628" />
              <Text style={styles.contactButtonText}>Kontakta oss</Text>
            </TouchableOpacity>
            
            <TouchableOpacity 
              style={styles.tableButton}
              onPress={() => router.push('/(tabs)/tabell')}
            >
              <Ionicons name="trophy" size={18} color="#ffc107" />
              <Text style={styles.tableButtonText}>Utforska tabellen</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Footer */}
        <View style={styles.footer}>
          <View style={styles.footerLogo}>
            <Ionicons name="football" size={24} color="#ffc107" />
            <Text style={styles.footerTitle}>Fotbollsliv.com</Text>
          </View>
          <Text style={styles.footerTagline}>Sveriges nationella super-maratontabell</Text>
          <Text style={styles.footerCopyright}>© 2025 Fotbollsliv.com. Alla rättigheter förbehållna.</Text>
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
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 24,
  },
  headerLabel: {
    color: '#ffc107',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 6,
  },
  headerTitle: {
    color: '#ffffff',
    fontSize: 28,
    fontWeight: 'bold',
    marginBottom: 12,
  },
  headerSubtitle: {
    color: '#9ca3af',
    fontSize: 15,
    lineHeight: 22,
  },
  statsRow: {
    flexDirection: 'row',
    backgroundColor: '#0f172a',
    marginHorizontal: 16,
    borderRadius: 12,
    padding: 16,
    marginBottom: 24,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  statItem: {
    flex: 1,
    alignItems: 'center',
  },
  statNumber: {
    color: '#ffffff',
    fontSize: 20,
    fontWeight: 'bold',
  },
  statLabel: {
    color: '#9ca3af',
    fontSize: 11,
    marginTop: 4,
  },
  featuresSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  featureCard: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#1e3a5f',
    gap: 14,
  },
  featureContent: {
    flex: 1,
  },
  featureTitle: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600',
    marginBottom: 4,
  },
  featureDesc: {
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 18,
  },
  section: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  sectionTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 12,
  },
  contentCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  contentText: {
    color: '#d1d5db',
    fontSize: 14,
    lineHeight: 22,
  },
  highlight: {
    color: '#ffc107',
    fontWeight: '600',
  },
  formula: {
    backgroundColor: '#1e293b',
    borderRadius: 8,
    padding: 14,
    marginTop: 14,
  },
  formulaText: {
    color: '#ffc107',
    fontSize: 13,
    fontFamily: 'monospace',
    textAlign: 'center',
  },
  tableCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  tableHeader: {
    flexDirection: 'row',
    backgroundColor: '#1e293b',
    paddingVertical: 12,
    paddingHorizontal: 12,
  },
  tableHeaderText: {
    color: '#9ca3af',
    fontSize: 11,
    fontWeight: '600',
    textAlign: 'center',
  },
  tableRow: {
    flexDirection: 'row',
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  tableCell: {
    color: '#ffffff',
    fontSize: 12,
    textAlign: 'center',
  },
  multCell: {
    color: '#ffc107',
    fontWeight: '600',
  },
  exampleBox: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    marginTop: 14,
  },
  exampleTitle: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
    marginBottom: 8,
  },
  exampleText: {
    color: '#d1d5db',
    fontSize: 13,
    lineHeight: 20,
  },
  subheading: {
    color: '#ffffff',
    fontSize: 14,
    fontWeight: '600',
    marginTop: 16,
    marginBottom: 12,
  },
  divisionList: {
    gap: 8,
  },
  divisionItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  divisionName: {
    color: '#ffffff',
    fontSize: 13,
  },
  divisionCount: {
    color: '#9ca3af',
    fontSize: 13,
  },
  totalRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingTop: 12,
    marginTop: 8,
  },
  totalLabel: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
  },
  totalValue: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: 'bold',
  },
  contactSection: {
    backgroundColor: '#0f172a',
    marginHorizontal: 16,
    borderRadius: 16,
    padding: 24,
    marginBottom: 24,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  contactTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
    textAlign: 'center',
    marginBottom: 8,
  },
  contactText: {
    color: '#9ca3af',
    fontSize: 14,
    textAlign: 'center',
    lineHeight: 20,
    marginBottom: 20,
  },
  contactButtons: {
    flexDirection: 'row',
    gap: 12,
  },
  contactButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#ffc107',
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 8,
    gap: 8,
  },
  contactButtonText: {
    color: '#0a1628',
    fontWeight: '600',
    fontSize: 14,
  },
  tableButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'transparent',
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#ffc107',
    gap: 8,
  },
  tableButtonText: {
    color: '#ffc107',
    fontWeight: '600',
    fontSize: 14,
  },
  footer: {
    backgroundColor: '#0f172a',
    padding: 24,
    alignItems: 'center',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
  },
  footerLogo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 8,
  },
  footerTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  footerTagline: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 12,
  },
  footerCopyright: {
    color: '#6b7280',
    fontSize: 11,
  },
});
