"""
Complete team data for Swedish football - 400 teams across 6 divisions (2025 season).
Generated with realistic stats based on division level.
"""
import random

random.seed(42)  # Reproducible data

# Real Swedish football team names by division
ALLSVENSKAN_TEAMS = [
    ("Mjällby AIF", "MJÄ", "Blekinge"),
    ("Hammarby IF", "HAM", "Stockholm"),
    ("IF Elfsborg", "ELF", "Västra Götaland"),
    ("IFK Göteborg", "IFG", "Västra Götaland"),
    ("GAIS", "GAI", "Västra Götaland"),
    ("Djurgårdens IF", "DJU", "Stockholm"),
    ("Malmö FF", "MAL", "Skåne"),
    ("AIK", "AIK", "Stockholm"),
    ("IK Sirius", "SIR", "Uppsala"),
    ("BK Häcken", "HÄC", "Västra Götaland"),
    ("Halmstads BK", "HAL", "Halland"),
    ("IF Brommapojkarna", "BRO", "Stockholm"),
    ("Degerfors IF", "DEG", "Örebro"),
    ("IFK Norrköping", "NOR", "Östergötland"),
    ("Värnamo", "VÄR", "Jönköping"),
    ("Kalmar FF", "KFF", "Kalmar"),
]

SUPERETTAN_TEAMS = [
    ("Västerås SK", "VÄS", "Västmanland"),
    ("Örgryte IS", "ÖRG", "Västra Götaland"),
    ("IK Oddevold", "ODD", "Västra Götaland"),
    ("Falkenbergs FF", "FAL", "Halland"),
    ("Varbergs BoIS", "VAR", "Halland"),
    ("Helsingborgs IF", "HEL", "Skåne"),
    ("IK Brage", "BRA", "Dalarna"),
    ("Landskrona BoIS", "LAN", "Skåne"),
    ("Sandvikens IF", "SAN", "Gävleborg"),
    ("GIF Sundsvall", "GIF", "Västernorrland"),
    ("Östersunds FK", "ÖST", "Jämtland"),
    ("Örebro SK", "ÖRE", "Örebro"),
    ("Umeå FC", "UME", "Västerbotten"),
    ("Trelleborgs FF", "TRE", "Skåne"),
    ("Akropolis IF", "AKR", "Stockholm"),
    ("Jönköpings Södra IF", "JSI", "Jönköping"),
]

DIVISION_1_TEAMS = [
    ("Ljungskile SK", "LJU", "Västra Götaland"),
    ("Nordic United FC", "NUF", "Stockholm"),
    ("Hammarby TFF", "HTF", "Stockholm"),
    ("Norrby IF", "NOR", "Västra Götaland"),
    ("Hässleholms IF", "HÄS", "Skåne"),
    ("Vasalunds IF", "VAS", "Stockholm"),
    ("Stockholm Internazionale", "STI", "Stockholm"),
    ("IF Karlstad", "KAR", "Värmland"),
    ("Assyriska FF", "ASS", "Stockholm"),
    ("Lunds BK", "LUN", "Skåne"),
    ("FC Arlanda", "FCA", "Stockholm"),
    ("AFC Eskilstuna", "AFC", "Södermanland"),
    ("Ariana FC", "ARI", "Stockholm"),
    ("Sollentuna FK", "SOL", "Stockholm"),
    ("IFK Haninge", "HAN", "Stockholm"),
    ("Karlbergs BK", "KBK", "Stockholm"),
    ("Enköpings SK", "ENK", "Uppsala"),
    ("Täby FK", "TÄB", "Stockholm"),
    ("Hudiksvalls ABK", "HUD", "Gävleborg"),
    ("Gefle IF", "GEF", "Gävleborg"),
    ("Skövde AIK", "SKÖ", "Västra Götaland"),
    ("Trollhättans FK", "TRO", "Västra Götaland"),
    ("Sylvia IF", "SYL", "Östergötland"),
    ("Åtvidabergs FF", "ÅTV", "Östergötland"),
    ("Husqvarna FF", "HUS", "Jönköping"),
    ("Oskarshamns AIK", "OSK", "Kalmar"),
    ("Ängelholms FF", "ÄNG", "Skåne"),
    ("Kristianstads FF", "KRI", "Skåne"),
    ("Karlskrona AIF", "KAI", "Blekinge"),
    ("Torns IF", "TOR", "Skåne"),
    ("Utsiktens BK", "UTS", "Västra Götaland"),
    ("Lindome GIF", "LIG", "Västra Götaland"),
]

DIVISION_2_TEAMS = [
    ("Atvidabergs FF", "ATV", "Östergötland"),
    ("Järfälla IF", "JÄR", "Stockholm"),
    ("Laholms FK", "LAH", "Halland"),
    ("Tvååkers IF", "TVÅ", "Halland"),
    ("Falu BS", "FAB", "Dalarna"),
    ("FK Karlskrona", "FKK", "Blekinge"),
    ("FBK Karlstad", "FBK", "Värmland"),
    ("Rågsveds IF", "RÅG", "Stockholm"),
    ("Motala AIF", "MOT", "Östergötland"),
    ("IFK Luleå", "LUL", "Norrbotten"),
    ("Onsala BK", "ONS", "Halland"),
    ("Västra Frölunda IF", "VFI", "Västra Götaland"),
    ("Bollstanäs SK", "BOL", "Stockholm"),
    ("BK Forward", "FOR", "Örebro"),
    ("FoC Farsta FF", "FOC", "Stockholm"),
    ("Eskilsminne IF", "ESK", "Skåne"),
    ("Dalby GIF", "DAL", "Skåne"),
    ("Lödde IL", "LÖD", "Skåne"),
    ("Staffanstorps IF", "STA", "Skåne"),
    ("Höllvikens GIF", "HÖL", "Skåne"),
    ("FC Rosengård", "ROS", "Skåne"),
    ("Limhamn Bunkeflo", "LIM", "Skåne"),
    ("Vinslövs IF", "VIN", "Skåne"),
    ("Åstorps FF", "ÅST", "Skåne"),
    ("Nosaby IF", "NOS", "Skåne"),
    ("IFK Malmö", "IFM", "Skåne"),
    ("Lindsdals IF", "LIN", "Kalmar"),
    ("Mönsterås GoIF", "MÖN", "Kalmar"),
    ("Nybro IF", "NYB", "Kalmar"),
    ("Emmaboda IS", "EMM", "Kalmar"),
    ("Högsby IK", "HÖS", "Kalmar"),
    ("Bräcke IK", "BRÄ", "Jämtland"),
    ("Strömsunds IF", "STR", "Jämtland"),
    ("Sveg IK", "SVE", "Jämtland"),
    ("Frösö IF", "FRÖ", "Jämtland"),
    ("Brunflo FK", "BRU", "Jämtland"),
    ("Ytterhogdals IK", "YTT", "Gävleborg"),
    ("Söderhamns FF", "SÖD", "Gävleborg"),
    ("Bollnäs GIF", "BNS", "Gävleborg"),
    ("Valbo FF", "VAL", "Gävleborg"),
    ("Strömsbro IF", "SBR", "Gävleborg"),
    ("Gävle GIK", "GGK", "Gävleborg"),
    ("Härnösands FF", "HÄR", "Västernorrland"),
    ("Kramfors-Alliansen", "KRA", "Västernorrland"),
    ("Ånge IF", "ÅNG", "Västernorrland"),
    ("Sollefteå GIF", "SGI", "Västernorrland"),
    ("Timrå IK", "TIM", "Västernorrland"),
    ("Sundsvalls DFF", "SDF", "Västernorrland"),
    ("Piteå IF", "PIT", "Norrbotten"),
    ("Bodens BK", "BOD", "Norrbotten"),
    ("Kiruna FF", "KIR", "Norrbotten"),
    ("Gällivare Malmbergets FF", "GÄL", "Norrbotten"),
    ("Älvsbyns IF", "ÄLV", "Norrbotten"),
    ("Morön BK", "MOR", "Norrbotten"),
    ("Storfors AIK", "STO", "Värmland"),
    ("Filipstads IF", "FIL", "Värmland"),
    ("Arvika FK", "ARV", "Värmland"),
    ("Säffle SK", "SÄF", "Värmland"),
    ("Karlskoga BK", "KBK", "Örebro"),
    ("Lindesberg IF", "LBG", "Örebro"),
    ("Kumla SK", "KUM", "Örebro"),
    ("Hallsbergs BK", "HBK", "Örebro"),
    ("Köpings IS", "KÖP", "Västmanland"),
    ("Arboga Södra IF", "ARB", "Västmanland"),
    ("Sala FF", "SAL", "Västmanland"),
    ("Skinnskattebergs AIK", "SKI", "Västmanland"),
    ("Tierps IF", "TIE", "Uppsala"),
    ("Almunge IK", "ALM", "Uppsala"),
    ("Storvreta IK", "SVR", "Uppsala"),
    ("Knivsta IK", "KNI", "Uppsala"),
    ("Strängnäs AIF", "STÄ", "Södermanland"),
    ("Nyköpings BIS", "NYK", "Södermanland"),
    ("Katrineholms SK", "KSK", "Södermanland"),
    ("Flens IF", "FLE", "Södermanland"),
    ("Oxelösunds IK", "OXE", "Södermanland"),
    ("Mjölby AI", "MJÖ", "Östergötland"),
    ("Finspångs FK", "FIN", "Östergötland"),
    ("Norrköpings IF", "NIF", "Östergötland"),
    ("Vadstena GIK", "VAD", "Östergötland"),
    ("Kisa BK", "KIS", "Östergötland"),
    ("Tranås BoIS", "TRA", "Jönköping"),
    ("Gnosjö IF", "GNO", "Jönköping"),
    ("Vetlanda BK", "VET", "Jönköping"),
    ("Nässjö IF", "NÄS", "Jönköping"),
]

DIVISION_3_TEAMS = [
    ("Karlslunds IF FK", "KIF", "Örebro"),
    ("Dalstorps IF", "DLS", "Västra Götaland"),
    ("IFK Eskilstuna", "IES", "Södermanland"),
    ("Lindö FF", "LDÖ", "Östergötland"),
    ("Forshaga IF", "FSH", "Värmland"),
    ("Fränsta IK", "FRÄ", "Västernorrland"),
    ("IF Karlstad FU", "KFU", "Värmland"),
    ("Alingsås IF FF", "ALI", "Västra Götaland"),
    ("Boo FF", "BOO", "Stockholm"),
    ("Tyresö FF", "TYR", "Stockholm"),
    ("Haninge IK", "HIK", "Stockholm"),
    ("Värmdö IF", "VMD", "Stockholm"),
    ("Nacka FF", "NAC", "Stockholm"),
    ("Saltsjöbadens IF", "SAB", "Stockholm"),
    ("Enskede IK", "ENS", "Stockholm"),
    ("Hägersten IF", "HÄG", "Stockholm"),
    ("Spårvägens FF", "SPÅ", "Stockholm"),
    ("Bagarmossen Kärrtorp BK", "BAG", "Stockholm"),
    ("Älta IF", "ÄLT", "Stockholm"),
    ("Djursholms SK", "DJS", "Stockholm"),
    ("Danderyds SK", "DAN", "Stockholm"),
    ("Lidingö FK", "LID", "Stockholm"),
    ("Solna FK", "SNF", "Stockholm"),
    ("Sundbybergs IK", "SBK", "Stockholm"),
    ("Järna SK", "JSK", "Södermanland"),
    ("Gnesta IF", "GNE", "Södermanland"),
    ("Vingåkers IF", "VÅK", "Södermanland"),
    ("Hallstahammar SK", "HSK", "Västmanland"),
    ("Surahammar IF", "SUR", "Västmanland"),
    ("Norbergs IF", "NBG", "Västmanland"),
    ("Fagersta Södra IK", "FSI", "Västmanland"),
    ("Hedemora SK", "HED", "Dalarna"),
    ("Borlänge IF", "BOR", "Dalarna"),
    ("Leksands IF FK", "LEK", "Dalarna"),
    ("Mora IK FK", "MRA", "Dalarna"),
    ("Avesta AIK", "AVE", "Dalarna"),
    ("Ludvika FK", "LUD", "Dalarna"),
    ("Rättvik IK", "RÄT", "Dalarna"),
    ("Gagnefs IF", "GAG", "Dalarna"),
    ("Malung-Sälens FK", "MSF", "Dalarna"),
    ("Stenungsunds IF", "STE", "Västra Götaland"),
    ("Kungälvs FK", "KUF", "Västra Götaland"),
    ("Mölndals IF", "MÖL", "Västra Götaland"),
    ("Partille IF FK", "PAR", "Västra Götaland"),
    ("Landvetter IF", "LAV", "Västra Götaland"),
    ("Härryda BK", "HÄB", "Västra Götaland"),
    ("Kungsbacka IF", "KBI", "Halland"),
    ("Hylte/Halmia IF", "HYL", "Halland"),
    ("Getinge IF", "GET", "Halland"),
    ("Snöstorp Nyhem FF", "SNY", "Halland"),
    ("Harplinge IF", "HAR", "Halland"),
    ("Borås IF", "BIF", "Västra Götaland"),
    ("Sjömarkens IF", "SJÖ", "Västra Götaland"),
    ("Fristad GoIF", "FRI", "Västra Götaland"),
    ("Bollebygds IF", "BBY", "Västra Götaland"),
    ("Marks BoIS", "MAB", "Västra Götaland"),
    ("Tidaholms GoIF", "TID", "Västra Götaland"),
    ("Falköpings FK", "FFK", "Västra Götaland"),
    ("Skara FC", "SKA", "Västra Götaland"),
    ("Lidköpings FK", "LFK", "Västra Götaland"),
    ("Vara SK", "VRA", "Västra Götaland"),
    ("Mariestad BoIS", "MBI", "Västra Götaland"),
    ("Töreboda IK", "TÖR", "Västra Götaland"),
    ("Tibro AIK", "TIB", "Västra Götaland"),
    ("Hjo IK", "HJO", "Västra Götaland"),
    ("Vänersborgs FK", "VBF", "Västra Götaland"),
    ("Åmåls IF", "ÅMÅ", "Västra Götaland"),
    ("Bengtsfors IF", "BEN", "Västra Götaland"),
    ("Melleruds IF", "MEL", "Västra Götaland"),
    ("Dals-Eds IF", "DEI", "Västra Götaland"),
    ("Munkedals IF", "MUN", "Västra Götaland"),
    ("Lysekils IF", "LYS", "Västra Götaland"),
    ("Tanums IF", "TAN", "Västra Götaland"),
    ("Strömstads IF", "SSI", "Västra Götaland"),
    ("Uddevalla IFK", "UDD", "Västra Götaland"),
    ("Orust IS", "OIS", "Västra Götaland"),
    ("Tjörns BK", "TJÖ", "Västra Götaland"),
    ("Öckerö IF", "ÖCK", "Västra Götaland"),
    ("Surte IS", "SIS", "Västra Götaland"),
    ("Nödinge SK", "NÖD", "Västra Götaland"),
    ("Ale-Surte FK", "ASF", "Västra Götaland"),
    ("Björlanda IF", "BJÖ", "Västra Götaland"),
    ("Torslanda IK", "TIK", "Västra Götaland"),
    ("Hovås Billdal IF", "HOV", "Västra Götaland"),
    ("Kullavik IF", "KUL", "Västra Götaland"),
    ("Askim IK", "ASK", "Västra Götaland"),
    ("Frölunda FC", "FFC", "Västra Götaland"),
    ("Kortedala IF", "KOR", "Västra Götaland"),
    ("Bergsjö IF", "BEG", "Västra Götaland"),
    ("Angered BK", "ABK", "Västra Götaland"),
    ("Lärje-Angered IF", "LÄR", "Västra Götaland"),
    ("Gunnilse IS", "GUN", "Västra Götaland"),
    ("Sävedalen IF", "SÄV", "Västra Götaland"),
    ("Kållered SK", "KÅL", "Västra Götaland"),
    ("Hisingsbacka FC", "HIS", "Västra Götaland"),
    ("Lundby IF", "LBY", "Västra Götaland"),
    ("Backa IF", "BAC", "Västra Götaland"),
    ("Romelanda UF", "ROM", "Västra Götaland"),
    ("Starrkärr IF", "STK", "Västra Götaland"),
    ("Lilla Edet FK", "LEF", "Västra Götaland"),
    ("Alvesta GoIF", "ALG", "Kronoberg"),
    ("Ljungby IF", "LJB", "Kronoberg"),
    ("Växjö BK", "VBK", "Kronoberg"),
    ("Lessebo GoIF", "LES", "Kronoberg"),
    ("Tingsryds AIF", "TIN", "Kronoberg"),
    ("Markaryd/Strömsnäs IF", "MSI", "Kronoberg"),
    ("Sölvesborgs GoIF", "SÖL", "Blekinge"),
    ("Ronneby BK", "RON", "Blekinge"),
    ("Olofströms IF", "OLO", "Blekinge"),
    ("Karlshamns IF", "KHN", "Blekinge"),
    ("Vilhelmina IK", "VIL", "Västerbotten"),
    ("Dorotea IF", "DOR", "Västerbotten"),
    ("Storuman IK", "STU", "Västerbotten"),
    ("Lycksele IF", "LYC", "Västerbotten"),
    ("Skellefteå FF", "SKE", "Västerbotten"),
    ("Bureå IF", "BUR", "Västerbotten"),
    ("Boliden IK", "BLI", "Västerbotten"),
    ("Robertsfors IK", "ROB", "Västerbotten"),
    ("Nordmaling IK", "NML", "Västerbotten"),
    ("Vännäs HC FK", "VHC", "Västerbotten"),
    ("Örnsköldsvik FF", "ÖVK", "Västernorrland"),
    ("Domsjö IF", "DOM", "Västernorrland"),
    ("Anundsjö IF", "ANU", "Västernorrland"),
    ("Bik SK", "BIK", "Västernorrland"),
    ("Kubikenborgs IF", "KUB", "Västernorrland"),
    ("Stöde IF", "STD", "Västernorrland"),
    ("Matfors IF", "MAT", "Västernorrland"),
    ("Njurunda IK", "NJU", "Västernorrland"),
    ("Sidsjö-Böle IF", "SID", "Västernorrland"),
    ("Sund IF", "SUN", "Västernorrland"),
    ("Ljunga IF", "LJU", "Västernorrland"),
    ("Torpshammar IK", "TPH", "Västernorrland"),
    ("Bergnäsets AIK", "BGN", "Norrbotten"),
    ("Luleå SK", "LSK", "Norrbotten"),
    ("Notvikens IK", "NOT", "Norrbotten"),
    ("Sävast AIF", "SVA", "Norrbotten"),
    ("Gammelstads IF", "GAM", "Norrbotten"),
    ("Råneå SK", "RÅN", "Norrbotten"),
    ("Kalix IF", "KAX", "Norrbotten"),
    ("Överkalix SK", "ÖVR", "Norrbotten"),
    ("Haparanda FF", "HAP", "Norrbotten"),
    ("Pajala IF", "PAJ", "Norrbotten"),
]

DIVISION_4_TEAMS = [
    ("Högsjö BK", "HÖG", "Södermanland"),
    ("Parsian IF", "PRS", "Stockholm"),
    ("Syrianska IF Kerburan", "SYR", "Södermanland"),
    ("Heby AIF", "HEB", "Uppsala"),
    ("Spånga IS FK", "SFK", "Stockholm"),
    ("Vaxholms SK", "VAX", "Stockholm"),
    ("Gustavsbergs IF", "GUS", "Stockholm"),
    ("Berga IK", "BGA", "Stockholm"),
    ("Drottningholms SK", "DRS", "Stockholm"),
    ("Bromsten IF", "BMT", "Stockholm"),
    ("Hässelby SK", "HSS", "Stockholm"),
    ("Beckomberga IF", "BEC", "Stockholm"),
    ("Kista SC", "KSC", "Stockholm"),
    ("Rinkeby United", "RIN", "Stockholm"),
    ("Tensta FF", "TEN", "Stockholm"),
    ("Husby FF", "HSB", "Stockholm"),
    ("Akalla IF", "AKA", "Stockholm"),
    ("Märsta SC", "MÄR", "Stockholm"),
    ("Sigtuna IK", "SIG", "Stockholm"),
    ("Rosersberg IK", "RSB", "Stockholm"),
    ("Vallentuna BK", "VBK", "Stockholm"),
    ("Åkersberga BK", "ÅBK", "Stockholm"),
    ("Österåker United", "ÖÅK", "Stockholm"),
    ("Norrtälje IF", "NIF", "Stockholm"),
    ("Rimbo IF", "RIM", "Stockholm"),
    ("Hallstavik SK", "HVK", "Stockholm"),
    ("Nynäshamns IF", "NYN", "Stockholm"),
    ("Ösmo IF", "ÖSM", "Stockholm"),
    ("Handen BK", "HBK", "Stockholm"),
    ("Jordbro IF", "JOR", "Stockholm"),
    ("Skogås-Trångsunds FK", "SKT", "Stockholm"),
    ("Vendelsö IK", "VDÖ", "Stockholm"),
    ("Huddinge IF", "HDG", "Stockholm"),
    ("Segeltorp IK", "SEG", "Stockholm"),
    ("Bredäng IK", "BDG", "Stockholm"),
    ("Skärholmen FF", "SHN", "Stockholm"),
    ("Fittja IF", "FIT", "Stockholm"),
    ("Tumba FK", "TUM", "Stockholm"),
    ("Salem IF", "SLM", "Stockholm"),
    ("Södertälje FK", "STK", "Södermanland"),
    ("Enhörna SK", "ENH", "Södermanland"),
    ("Eskilstuna City FK", "ECF", "Södermanland"),
    ("Torshälla/Nyby IS", "TNI", "Södermanland"),
    ("Hällbybrunn IF", "HLL", "Södermanland"),
    ("Mariefred IK", "MFK", "Södermanland"),
    ("Malmköping IF", "MKP", "Södermanland"),
    ("Sparreholm IK", "SPH", "Södermanland"),
    ("Flen/Malmköping FK", "FMF", "Södermanland"),
    ("Bälinge IF", "BÄL", "Uppsala"),
    ("Rasbo IK", "RAS", "Uppsala"),
    ("Vattholma IF", "VAT", "Uppsala"),
    ("Björklinge SK", "BJK", "Uppsala"),
    ("Östhammar IS", "ÖHM", "Uppsala"),
    ("Skutskärs IF", "SKU", "Uppsala"),
    ("Valbo IF", "VIF", "Gävleborg"),
    ("Ockelbo IF", "OCK", "Gävleborg"),
    ("Ljusdals IF", "LDS", "Gävleborg"),
    ("Bergvik IF", "BVK", "Gävleborg"),
    ("Kilafors IF", "KLF", "Gävleborg"),
    ("Forsa IF", "FRS", "Gävleborg"),
    ("Delsbo IF", "DLB", "Gävleborg"),
    ("Järvsö IF", "JVÖ", "Gävleborg"),
    ("Alfta GIF", "AGF", "Gävleborg"),
    ("Arbrå BK", "ABK", "Gävleborg"),
    ("Edsbyn IF", "EDB", "Gävleborg"),
    ("Bollnäs IK", "BIK", "Gävleborg"),
    ("Norrala IF", "NRA", "Gävleborg"),
    ("Stugsund IK", "STS", "Gävleborg"),
    ("Iggesund IK", "IGG", "Gävleborg"),
    ("Hudiksvalls FF", "HFF", "Gävleborg"),
    ("Bergsjö IF FK", "BSF", "Gävleborg"),
    ("Hassela IF", "HAS", "Gävleborg"),
    ("Njutånger IK", "NJT", "Gävleborg"),
    ("Delsbo IF FK", "DIF", "Gävleborg"),
    ("Grisslehamns AIF", "GRI", "Stockholm"),
    ("Norrtälje FF", "NFF", "Stockholm"),
    ("Gimo IF", "GMO", "Uppsala"),
    ("Alunda IK", "ALU", "Uppsala"),
    ("Öregrund IK", "ÖRG", "Uppsala"),
    ("Forsmarks IF", "FSM", "Uppsala"),
    ("Heby IF", "HIF", "Uppsala"),
    ("Morgongåva BK", "MGB", "Uppsala"),
    ("Harbo IF", "HRB", "Uppsala"),
    ("Fellingsbro GoIF", "FLG", "Örebro"),
    ("Nora BK", "NRA", "Örebro"),
    ("Hällefors IK", "HFK", "Örebro"),
    ("Kopparbergs/Ljusnarsbergs IF", "KLI", "Örebro"),
    ("Frövi IK", "FRV", "Örebro"),
    ("Ervalla IK", "ERV", "Örebro"),
    ("Laxå IF", "LAX", "Örebro"),
    ("Askersunds BK", "ASK", "Örebro"),
    ("Degerfors/Karlskoga FK", "DKF", "Örebro"),
    ("Storfors AIK FK", "SAF", "Värmland"),
    ("Kristinehamns FK", "KHF", "Värmland"),
    ("Hagfors IF", "HGF", "Värmland"),
    ("Sunne IK", "SNI", "Värmland"),
    ("Torsby IF", "TBI", "Värmland"),
    ("Munkfors IF", "MIF", "Värmland"),
    ("Grums IK", "GRU", "Värmland"),
    ("Skoghalls IF", "SGH", "Värmland"),
    ("Hammarö IF", "HMÖ", "Värmland"),
    ("Forshaga IF FK", "FFI", "Värmland"),
    ("Kils AIK", "KAK", "Värmland"),
    ("Edsvalla IF", "EDV", "Värmland"),
    ("Skattkärrs IF", "SKT", "Värmland"),
    ("Molkoms IF", "MOL", "Värmland"),
    ("Deje IF", "DEJ", "Värmland"),
    ("Nykroppa IF", "NKI", "Värmland"),
]


def _gen_stats(division: str, rank_in_div: int, total_in_div: int, matches: int):
    """Generate realistic stats for a team based on division position."""
    # Better teams higher up
    quality = 1.0 - (rank_in_div / total_in_div)  # 1.0 = best, 0.0 = worst
    noise = random.uniform(-0.1, 0.1)
    quality = max(0.05, min(0.95, quality + noise))

    wins = max(0, min(matches, int(matches * quality * random.uniform(0.5, 0.85))))
    remaining = matches - wins
    draws = max(0, min(remaining, int(remaining * random.uniform(0.2, 0.5))))
    losses = remaining - draws
    points = wins * 3 + draws

    goals_per_win = random.uniform(1.5, 3.0)
    goals_per_draw = random.uniform(0.5, 1.5)
    goals_per_loss = random.uniform(0.3, 1.2)
    goals_for = int(wins * goals_per_win + draws * goals_per_draw + losses * goals_per_loss)

    concede_per_win = random.uniform(0.2, 0.8)
    concede_per_draw = random.uniform(0.5, 1.5)
    concede_per_loss = random.uniform(1.2, 2.5)
    goals_against = int(wins * concede_per_win + draws * concede_per_draw + losses * concede_per_loss)

    multipliers = {
        "Allsvenskan": 3.0, "Superettan": 2.5, "Division 1": 2.0,
        "Division 2": 1.6, "Division 3": 1.2, "Division 4": 1.0,
    }
    m = multipliers.get(division, 1.0)
    weighted_points = round(points * m, 1)

    return {
        "matches_played": matches,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_difference": goals_for - goals_against,
        "points": points,
        "weighted_points": weighted_points,
    }


def generate_season_2025():
    """Generate complete 2025 season data for ~400 teams."""
    all_teams = []
    division_config = [
        ("Allsvenskan", ALLSVENSKAN_TEAMS, 30),
        ("Superettan", SUPERETTAN_TEAMS, 30),
        ("Division 1", DIVISION_1_TEAMS, 30),
        ("Division 2", DIVISION_2_TEAMS, 26),
        ("Division 3", DIVISION_3_TEAMS, 22),
        ("Division 4", DIVISION_4_TEAMS, 22),
    ]

    for division, teams, matches in division_config:
        total = len(teams)
        for i, (name, short, county) in enumerate(teams):
            stats = _gen_stats(division, i, total, matches)
            all_teams.append({
                "team_name": name,
                "team_short": short,
                "division": division,
                "county": county,
                **stats,
            })

    # Sort by weighted_points descending and assign global rank
    all_teams.sort(key=lambda x: x["weighted_points"], reverse=True)
    for i, t in enumerate(all_teams):
        t["rank"] = i + 1

    return all_teams


def generate_season_2026():
    """Generate 2026 season data - season not started, all zeros."""
    all_teams = []
    division_config = [
        ("Allsvenskan", ALLSVENSKAN_TEAMS),
        ("Superettan", SUPERETTAN_TEAMS),
        ("Division 1", DIVISION_1_TEAMS),
        ("Division 2", DIVISION_2_TEAMS),
        ("Division 3", DIVISION_3_TEAMS),
        ("Division 4", DIVISION_4_TEAMS),
    ]

    rank = 1
    for division, teams in division_config:
        for name, short, county in teams:
            all_teams.append({
                "rank": rank,
                "team_name": name,
                "team_short": short,
                "division": division,
                "county": county,
                "matches_played": 0,
                "wins": 0,
                "draws": 0,
                "losses": 0,
                "goals_for": 0,
                "goals_against": 0,
                "goal_difference": 0,
                "points": 0,
                "weighted_points": 0.0,
            })
            rank += 1

    return all_teams


def generate_top_scorers_2025(teams_data):
    """Generate top scorers based on team data."""
    scorers = []
    multipliers = {
        "Allsvenskan": 3.0, "Superettan": 2.5, "Division 1": 2.0,
        "Division 2": 1.6, "Division 3": 1.2, "Division 4": 1.0,
    }

    first_names = [
        "August", "Ibrahim", "Amar", "Nahir", "Leo", "Noah", "Alfons",
        "Vilmer", "Granit", "Kamil", "Linus", "Eythor", "Max", "William",
        "Ishak", "David", "Lukas", "Pa Amat", "Erik", "Robbie", "Adam",
        "Martin", "Albin", "Oscar", "Emil", "Viktor", "Alexander", "Sebastian",
        "Gustav", "Fredrik", "Johan", "Anders", "Daniel", "Marcus", "Rasmus",
        "Simon", "Niklas", "Pontus", "Robin", "Joel", "Hugo", "Elias",
        "Samuel", "Kevin", "Felix", "Oliver", "Axel", "Carl", "Mattias",
        "Christoffer",
    ]
    last_names = [
        "Priske Flyger", "Diabate", "Muhsin", "Besara", "Walta", "Christoffersson",
        "Nygaard", "Tyrén", "Hana", "Dudziak", "Zetterström", "Björgolfsson",
        "Fenger", "Videhult", "Shamoun", "Johannesson", "Sunesson", "Dibba",
        "Lindell", "Ure", "Jemal", "Andersson", "Eriksson", "Larsson",
        "Nilsson", "Johansson", "Karlsson", "Svensson", "Olsson", "Persson",
        "Pettersson", "Gustafsson", "Jonsson", "Lindberg", "Magnusson",
        "Lindström", "Olofsson", "Lindgren", "Axelsson", "Berg", "Lundberg",
        "Nordin", "Sandberg", "Sjöberg", "Forsberg", "Engström", "Holm",
        "Lund", "Strand", "Nyberg",
    ]

    random.seed(42)
    # Pick ~50 scorers from top teams
    top_teams = [t for t in teams_data if t["goals_for"] > 20]
    random.shuffle(top_teams)

    for i, team in enumerate(top_teams[:50]):
        fn = first_names[i % len(first_names)]
        ln = last_names[i % len(last_names)]
        div = team["division"]
        mult = multipliers.get(div, 1.0)
        matches = max(1, team["matches_played"] - random.randint(0, 5))
        goals = max(1, int(team["goals_for"] * random.uniform(0.2, 0.5)))
        weighted = round(goals * mult, 1)

        scorers.append({
            "rank": 0,
            "player_name": f"{fn} {ln}",
            "team_name": team["team_name"],
            "division": div,
            "goals": goals,
            "matches": matches,
            "weighted_goals": weighted,
            "multiplier": mult,
        })

    # Sort by weighted_goals descending
    scorers.sort(key=lambda x: x["weighted_goals"], reverse=True)
    for i, s in enumerate(scorers):
        s["rank"] = i + 1

    return scorers


# Generate all data at module load (deterministic due to seed)
MARATHON_TABLE_2025 = generate_season_2025()
MARATHON_TABLE_2026 = generate_season_2026()
TOP_SCORERS_2025 = generate_top_scorers_2025(MARATHON_TABLE_2025)
DIVISIONS = ["Allsvenskan", "Superettan", "Division 1", "Division 2", "Division 3", "Division 4"]
