import React from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';

const MULTIPLIERS = [
  { level: 1, division: 'Allsvenskan', mult: '×3.0', win: '9.0', draw: '3.0', tag: 'Högst' },
  { level: 2, division: 'Superettan', mult: '×2.5', win: '7.5', draw: '2.5' },
  { level: 3, division: 'Division 1', mult: '×2.0', win: '6.0', draw: '2.0' },
  { level: 4, division: 'Division 2', mult: '×1.6', win: '4.8', draw: '1.6' },
  { level: 5, division: 'Division 3', mult: '×1.3', win: '3.9', draw: '1.3' },
  { level: 6, division: 'Division 4', mult: '×1.0', win: '3.0', draw: '1.0' },
  { level: 7, division: 'Division 5', mult: '×0.8', win: '2.4', draw: '0.8' },
  { level: 8, division: 'Division 6', mult: '×0.6', win: '1.8', draw: '0.6' },
  { level: 9, division: 'Division 7', mult: '×0.4', win: '1.2', draw: '0.4' },
];

const DIVISIONS_2026 = [
  { name: 'Allsvenskan', teams: 16 },
  { name: 'Superettan', teams: 16 },
  { name: 'Division 1 (Ettan)', teams: 32 },
  { name: 'Division 2', teams: 84 },
  { name: 'Division 3', teams: 144 },
  { name: 'Division 4', teams: 364 },
];

const COMING_SOON = [
  { name: 'Division 4 (fler serier)', status: 'Pågår' },
  { name: 'Division 5', teams: '~300 lag' },
  { name: 'Division 6', teams: '~400 lag' },
  { name: 'Division 7', teams: '~500 lag' },
];

function FeatureCard({ icon, title, desc }: { icon: string; title: string; desc: string }) {
  return (
    <View style={styles.featureCard}>
      <Ionicons name={icon as any} size={22} color="#ffc107" />
      <Text style={styles.featureTitle}>{title}</Text>
      <Text style={styles.featureDesc}>{desc}</Text>
    </View>
  );
}

export default function OmScreen() {
  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={() => router.back()} data-testid="om-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Om Fotbollsliv</Text>
        </View>

        {/* Intro */}
        <View style={styles.introCard}>
          <Text style={styles.introText}>
            En unik super-maratontabell som rankar alla svenska herrfotbollsklubbar i en gemensam tabell — oavsett division.
          </Text>
        </View>

        {/* Features Grid */}
        <View style={styles.featuresGrid}>
          <FeatureCard icon="checkmark-shield-outline" title="Riktig data" desc="Verifierad statistik från officiella källor" />
          <FeatureCard icon="scale-outline" title="Viktade poäng" desc="Rättvist system som belönar alla nivåer" />
          <FeatureCard icon="refresh-outline" title="Dagliga uppdateringar" desc="Automatisk uppdatering varje kväll" />
          <FeatureCard icon="layers-outline" title="Alla divisioner" desc="Från Allsvenskan till Division 4 — och fler kommer" />
        </View>

        {/* Vision */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Vår vision</Text>
          <Text style={styles.bodyText}>
            Fotbollsliv skapades för att ge <Text style={styles.bold}>alla svenska fotbollsklubbar</Text> en plats på kartan. Oavsett om du hejar på ett Allsvenskt storlag eller en lokal Division 3-klubb, förtjänar ditt lag att synas.
          </Text>
          <Text style={[styles.bodyText, { marginTop: 10 }]}>
            Vi tror att fotboll handlar om mer än bara toppen av pyramiden. Genom att samla alla lag i en gemensam ranking skapar vi en unik överblick av svensk herrfotboll.
          </Text>
        </View>

        {/* How it works */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Hur det fungerar</Text>
          <Text style={styles.bodyText}>
            Till skillnad från en vanlig serietabell tar vår maratontabell hänsyn till vilken division laget spelar i genom ett <Text style={styles.bold}>viktningssystem</Text>.
          </Text>
          <Text style={[styles.bodyText, { marginTop: 10 }]}>
            Ett lag i Allsvenskan får lite mer poäng per vinst än ett lag i lägre divisioner — men skillnaden är måttlig. Det innebär att ett framgångsrikt Division 3-lag kan klättra högre än ett medelmåttigt Allsvenskt lag!
          </Text>
        </View>

        {/* Formula */}
        <View style={styles.formulaCard}>
          <Text style={styles.formulaLabel}>Poängsystemet</Text>
          <Text style={styles.formulaText}>Viktade Poäng = (Vinster × 3 + Oavgjorda × 1) × Multiplikator</Text>
        </View>

        {/* Multiplier Table */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Divisionsmultiplikatorer</Text>
          <View style={styles.table}>
            <View style={styles.tableHeaderRow}>
              <Text style={[styles.tableHeader, { flex: 0.5 }]}>Nivå</Text>
              <Text style={[styles.tableHeader, { flex: 1.5 }]}>Division</Text>
              <Text style={[styles.tableHeader, { flex: 0.8 }]}>Mult.</Text>
              <Text style={[styles.tableHeader, { flex: 0.7 }]}>Vinst</Text>
              <Text style={[styles.tableHeader, { flex: 0.7 }]}>Oavg.</Text>
            </View>
            {MULTIPLIERS.map((m) => (
              <View key={m.level} style={[styles.tableRow, m.level <= 2 && styles.tableRowHighlight]}>
                <Text style={[styles.tableCell, { flex: 0.5 }]}>{m.level}</Text>
                <View style={{ flex: 1.5, flexDirection: 'row', alignItems: 'center', gap: 4 }}>
                  <Text style={styles.tableCell}>{m.division}</Text>
                  {m.tag && <Text style={styles.tableBadge}>{m.tag}</Text>}
                </View>
                <Text style={[styles.tableCell, styles.tableCellBold, { flex: 0.8 }]}>{m.mult}</Text>
                <Text style={[styles.tableCell, { flex: 0.7, color: '#10b981' }]}>{m.win}</Text>
                <Text style={[styles.tableCell, { flex: 0.7, color: '#f59e0b' }]}>{m.draw}</Text>
              </View>
            ))}
          </View>

          <View style={styles.exampleCard}>
            <Ionicons name="bulb-outline" size={16} color="#ffc107" />
            <Text style={styles.exampleText}>
              <Text style={styles.bold}>Exempel:</Text> En vinst i Allsvenskan ger 9.0 VP medan en vinst i Division 3 ger 3.9 VP. Lag i lägre divisioner kan nå höga placeringar genom många segrar.
            </Text>
          </View>
        </View>

        {/* Data Coverage */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Datatäckning 2026</Text>
          <Text style={styles.bodyText}>
            Vi samlar <Text style={styles.bold}>verifierad data</Text> från officiella källor. Databasen uppdateras automatiskt varje kväll kl 23:00.
          </Text>
          <Text style={[styles.subsectionTitle, { marginTop: 16 }]}>Aktiva divisioner</Text>
          {DIVISIONS_2026.map((d) => (
            <View key={d.name} style={styles.divisionRow}>
              <Text style={styles.divisionName}>{d.name}</Text>
              <Text style={styles.divisionTeams}>{d.teams} lag</Text>
            </View>
          ))}
          <View style={styles.totalRow}>
            <Text style={styles.totalLabel}>Totalt</Text>
            <Text style={styles.totalValue}>690+ lag</Text>
          </View>

          <Text style={[styles.subsectionTitle, { marginTop: 20 }]}>Kommer snart</Text>
          {COMING_SOON.map((d) => (
            <View key={d.name} style={styles.divisionRow}>
              <Text style={styles.divisionName}>{d.name}</Text>
              <Text style={[styles.divisionTeams, { color: d.status ? '#10b981' : '#6b7280' }]}>
                {d.status || d.teams}
              </Text>
            </View>
          ))}
          <Text style={{ color: '#6b7280', fontSize: 12, marginTop: 10, lineHeight: 18 }}>
            Data läggs till löpande när officiella källor blir tillgängliga
          </Text>
        </View>

        {/* CTA */}
        <View style={styles.ctaCard}>
          <Text style={styles.ctaTitle}>Har du frågor eller feedback?</Text>
          <Text style={styles.ctaText}>Saknas ditt lag? Hittat ett fel? Vi vill gärna höra från dig!</Text>
          <View style={styles.ctaButtons}>
            <TouchableOpacity style={styles.ctaPrimary} onPress={() => router.push('/kontakt')} data-testid="om-contact-btn">
              <Ionicons name="mail-outline" size={16} color="#0a1628" />
              <Text style={styles.ctaPrimaryText}>Kontakta oss</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.ctaSecondary} onPress={() => router.navigate('/(tabs)/tabell')} data-testid="om-table-btn">
              <Text style={styles.ctaSecondaryText}>Utforska tabellen</Text>
            </TouchableOpacity>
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
    flexDirection: 'row', alignItems: 'center', gap: 14,
    paddingHorizontal: 16, paddingTop: 16, paddingBottom: 12,
  },
  backButton: {
    width: 40, height: 40, borderRadius: 10,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  introCard: {
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#0f172a', borderRadius: 14, padding: 18,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  introText: { color: '#d1d5db', fontSize: 15, lineHeight: 23 },
  featuresGrid: {
    flexDirection: 'row', flexWrap: 'wrap', gap: 10,
    paddingHorizontal: 16, marginBottom: 20,
  },
  featureCard: {
    backgroundColor: '#0f172a', borderRadius: 12, padding: 14,
    width: '47%', flexGrow: 1, borderWidth: 1, borderColor: '#1e3a5f', gap: 6,
  },
  featureTitle: { color: '#fff', fontSize: 13, fontWeight: '700' },
  featureDesc: { color: '#9ca3af', fontSize: 11, lineHeight: 16 },
  section: {
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#0f172a', borderRadius: 14, padding: 18,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  sectionTitle: {
    color: '#ffc107', fontSize: 16, fontWeight: 'bold', marginBottom: 12,
  },
  subsectionTitle: { color: '#fff', fontSize: 14, fontWeight: '600', marginBottom: 10 },
  bodyText: { color: '#d1d5db', fontSize: 14, lineHeight: 22 },
  bold: { fontWeight: '700', color: '#fff' },
  formulaCard: {
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#1e3a5f', borderRadius: 12, padding: 16, alignItems: 'center',
  },
  formulaLabel: { color: '#9ca3af', fontSize: 11, fontWeight: '600', letterSpacing: 1, marginBottom: 8 },
  formulaText: { color: '#ffc107', fontSize: 13, fontWeight: '600', textAlign: 'center' },
  table: { marginTop: 4 },
  tableHeaderRow: { flexDirection: 'row', paddingVertical: 8, borderBottomWidth: 1, borderColor: '#1e3a5f' },
  tableHeader: { color: '#6b7280', fontSize: 10, fontWeight: '600', textTransform: 'uppercase' },
  tableRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: 9, borderBottomWidth: 1, borderColor: '#0a1628' },
  tableRowHighlight: { backgroundColor: '#1e293b', borderRadius: 6, marginHorizontal: -4, paddingHorizontal: 4 },
  tableCell: { color: '#d1d5db', fontSize: 12 },
  tableCellBold: { color: '#fff', fontWeight: '700' },
  tableBadge: { backgroundColor: '#ffc10720', color: '#ffc107', fontSize: 9, fontWeight: '700', paddingHorizontal: 5, paddingVertical: 1, borderRadius: 3, overflow: 'hidden' },
  exampleCard: {
    flexDirection: 'row', gap: 10, backgroundColor: '#1e293b',
    borderRadius: 8, padding: 12, marginTop: 14,
  },
  exampleText: { color: '#9ca3af', fontSize: 12, lineHeight: 18, flex: 1 },
  divisionRow: {
    flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center',
    paddingVertical: 10, borderBottomWidth: 1, borderColor: '#1e293b',
  },
  divisionName: { color: '#d1d5db', fontSize: 14 },
  divisionTeams: { color: '#ffc107', fontSize: 14, fontWeight: '600' },
  totalRow: {
    flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center',
    paddingVertical: 12, marginTop: 4,
  },
  totalLabel: { color: '#fff', fontSize: 15, fontWeight: 'bold' },
  totalValue: { color: '#ffc107', fontSize: 15, fontWeight: 'bold' },
  ctaCard: {
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#1e3a5f', borderRadius: 14, padding: 20, alignItems: 'center',
  },
  ctaTitle: { color: '#fff', fontSize: 16, fontWeight: 'bold', marginBottom: 6, textAlign: 'center' },
  ctaText: { color: '#9ca3af', fontSize: 13, textAlign: 'center', marginBottom: 16 },
  ctaButtons: { flexDirection: 'row', gap: 10 },
  ctaPrimary: {
    flexDirection: 'row', alignItems: 'center', gap: 6,
    backgroundColor: '#ffc107', paddingHorizontal: 16, paddingVertical: 10, borderRadius: 8,
  },
  ctaPrimaryText: { color: '#0a1628', fontSize: 13, fontWeight: '700' },
  ctaSecondary: {
    paddingHorizontal: 16, paddingVertical: 10, borderRadius: 8,
    borderWidth: 1, borderColor: '#ffc107',
  },
  ctaSecondaryText: { color: '#ffc107', fontSize: 13, fontWeight: '600' },
});
