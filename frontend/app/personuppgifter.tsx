import React from 'react';
import { View } from 'react-native';
import { Columns, Part } from '../components/Layout';
import { Page } from '../components/Page';
import { InlineLink } from '../components/Press';
import { Intro, Paragraph, SectionTitle, Title } from '../components/Texts';
import { EMAIL } from '../lib/navigation';
import { css } from '../lib/theme';

/** Whatever the site saves about somebody has to be in this text. It does not say anything about the notifications in the
 * apps yet, and it has to before the apps are released. */
export default function PersonalDataScreen() {
  const mail = <InlineLink href={`mailto:${EMAIL}`}>{EMAIL}</InlineLink>;
  return (
    <Page
      title="Personuppgifter"
      description="Vad Fotbollsliv sparar om dig, varför och hur länge. Du kan läsa hela sajten utan att berätta vem du är."
      isStill
    >
      <Title>Så hanterar vi dina uppgifter</Title>
      <Intro>
        Du kan läsa hela Fotbollsliv utan att berätta vem du är. Här står vad vi sparar, varför och hur länge. Vi säljer
        aldrig dina uppgifter.
      </Intro>

      <Columns isEven>
        <About title="Vem som ansvarar">
          <Paragraph>Ard Li Invest AB, org.nr 559162-9828, Stadshagsvägen 22, 112&nbsp;50 Stockholm.</Paragraph>
          <Paragraph>Vill du fråga något, eller få något rättat eller borttaget? Mejla {mail}.</Paragraph>
        </About>
        <About title="När du läser sajten">
          <Paragraph>
            Din IP-adress behövs för att sidan ska kunna skickas till dig. Vi sparar den inte själva, men den kan finnas en
            kort tid i loggen hos Vercel, som driver sajten åt oss. Loggen behövs för att hitta fel och stoppa angrepp.
          </Paragraph>
        </About>
      </Columns>

      <Columns isEven>
        <About title="Lag du följer">
          <Paragraph>
            Följer du lag utan konto sparas de bara i din webbläsare. Där sparas också hur lagen låg till när du senast
            kollade, så att vi kan visa vad som är nytt. Rensar du webbläsaren är allt borta.
          </Paragraph>
        </About>
        <About title="Om du säger ja till kakor">
          <Paragraph>
            Då räknar Google Analytics besöken och ser vad du gör på sajten, till exempel vilka lag du öppnar, jämför och
            följer. Så får vi veta vad som används mest.
          </Paragraph>
          <Paragraph>
            Google sparar två kakor i din webbläsare i upp till två år. Uppgifterna om enskilda besök tas bort efter två
            månader. Säger du nej sparas bara ditt svar. Du kan ändra dig när du vill, under Kakor längst ner på sidan.
          </Paragraph>
        </About>
      </Columns>

      <Columns isEven>
        <About title="Om du skapar ett konto">
          <Paragraph>
            Då sparar vi ditt namn, din e-postadress, vilka lag du följer och ditt lösenord i en form som ingen kan läsa. Det
            behövs för att du ska kunna logga in och se dina lag på en annan telefon eller dator. Kontot finns kvar tills du
            ber oss ta bort det.
          </Paragraph>
        </About>
        <About title="Spelare och andra som nämns">
          <Paragraph>
            Skytteligan visar spelarens namn, lag och antal mål. Nyheterna är rubriker från andra sajter och tas bort efter
            60 dagar.
          </Paragraph>
          <Paragraph>
            Källorna till resultaten står på sidan <InlineLink href="/om">Så räknar vi</InlineLink>, och varje nyhet visar
            varifrån den kommer. Är något fel, eller vill du inte vara med? Mejla oss.
          </Paragraph>
        </About>
      </Columns>

      <Columns isEven>
        <About title="Om du mejlar oss">
          <Paragraph>
            Vi sparar mejlet så länge vi behöver det för att hjälpa dig. Mejlen ligger hos Microsoft.
          </Paragraph>
        </About>
        <About title="De som hjälper oss">
          <Paragraph>
            Vercel driver sajten och MongoDB förvarar kontona. Servern och databasen finns i Stockholm. Microsoft sköter
            mejlen. Google räknar besöken, om du har sagt ja.
          </Paragraph>
          <Paragraph>
            Företagen är amerikanska och följer Data Privacy Framework, reglerna för personuppgifter som EU och USA har
            kommit överens om.
          </Paragraph>
        </About>
      </Columns>

      <Columns isEven>
        <About title="Varför vi får spara uppgifterna">
          <Paragraph>
            Kakorna bygger på ditt samtycke. Kontot är ett avtal mellan dig och oss. För IP-adresser, mejl och namn i tabeller
            och nyheter har vi ett berättigat intresse: sajten ska fungera, du ska få svar och vi vill berätta om svensk
            fotboll.
          </Paragraph>
        </About>
        <About title="Dina rättigheter">
          <Paragraph>
            Du kan få veta vad vi har sparat om dig, få det rättat eller borttaget och få en kopia. Du kan också säga nej till
            att vi använder uppgifterna, eller be oss vänta med det. Mejla oss, så svarar vi inom en månad.
          </Paragraph>
          <Paragraph>
            Tycker du att vi gör fel kan du klaga
            hos <InlineLink href="https://www.imy.se/">Integritetsskyddsmyndigheten</InlineLink>.
          </Paragraph>
          <Paragraph>Uppdaterad 31 december 2026.</Paragraph>
        </About>
      </Columns>
    </Page>
  );
}

function About({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Part>
      <View style={css('text')}>
        <SectionTitle>{title}</SectionTitle>
        {children}
      </View>
    </Part>
  );
}
