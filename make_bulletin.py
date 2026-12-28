#!/usr/bin/env python3
"""Gumshoe News Radio bulletin builder: script.txt -> one MP3 with ID3 chapters -> feed.xml (+ optional publish).
See README.md."""
import argparse, datetime as dt, email.utils, json, os, re, subprocess, sys, tempfile, shutil, urllib.request
from xml.sax.saxutils import escape
ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://hsverdlove.github.io/gumshoe-news"
TZ = dt.timezone(dt.timedelta(hours=-4))  # America/New_York (EDT); fine for feed timestamps
# Only Ava and Andrew, Multilingual voices only. Harry banned the third voice (Dec 15, 2026); Andrew falls back to Ava.
VOICES = {"ava": "en-US-AvaMultilingualNeural", "andrew": "en-US-AndrewMultilingualNeural"}
# sting = notes (Hz) ; each section type gets its own self-synthesized jingle
STINGS = {"open": [392, 523, 659, 784, 1047], "weather": [523, 659, 784], "us": [392, 494, 587], "world": [440, 554, 659],
          "markets": [330, 415, 494, 659], "tech": [587, 880, 740], "ai": [659, 988, 831], "cyber": [294, 370, 294, 440],
          "x": [494, 740, 988], "local": [587, 740, 880], "feel": [659, 784, 1047], "factoid": [1047, 1319], "close": [784, 659, 523, 392]}
SR = 24000
def sh(cmd): subprocess.run(cmd, check=True)
def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))

def make_sting(kind, out):
    notes = STINGS.get(kind, STINGS["open"]); n = len(notes); step = 0.18
    ins, flt = [], []
    for i, f in enumerate(notes):
        d = step if i < n - 1 else 0.9
        ins += ["-f", "lavfi", "-i", f"sine=f={f}:d={d}"]
        flt.append(f"[{i}]volume={0.30 if i < n-1 else 0.35}[s{i}]")
    chain = ";".join(flt) + ";" + "".join(f"[s{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,aecho=0.8:0.55:110:0.3,afade=t=out:st={step*(n-1)+0.5}:d=0.6,aresample={SR}[o]"
    sh(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", chain, "-map", "[o]", "-ac", "1", out])

def silence(sec, out): sh(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono", "-t", str(sec), out])

PRONUNCIATIONS = [(re.compile(r"\bnginx2root\b", re.I), "engine X to root"), (re.compile(r"\bWinnacunnet\b"), "Win-uh-CUN-it"), (re.compile(r"\bGuertin\b"), "GUR-tin"), (re.compile(r"\bDrupal\b"), "DROO-pull"), (re.compile(r"\bProfepa\b"), "pro-FEH-pah"), (re.compile(r"\bTfL\b"), "T F L"), (re.compile(r"\bStellos\b"), "STEL-ohs"), (re.compile(r"\bQuaise\b"), "Kwayz"), (re.compile(r"\bHeinrich\b"), "Hine-rick"), (re.compile(r"\bAli Al Salem\b"), "Ah-lee al Sah-lem"), (re.compile(r"\bOdesa\b"), "Oh-dess-uh"), (re.compile(r"\bThe Dalles\b"), "The Dals"), (re.compile(r"\bMAI\b"), "M-A-I"), (re.compile(r"\bPyPI\b"), "pie-pee-eye"), (re.compile(r"\bKnoy\b"), "Noy"), (re.compile(r"\bAlsace\b"), "Al-sass"), (re.compile(r"\bSozcu\b"), "Sooz-joo"), (re.compile(r"\bKhusnullin\b"), "Khoos-noo-lin"), (re.compile(r"\bHassabis\b"), "Ha-sah-biss"), (re.compile(r"\bFugaku\b"), "Foo-gah-koo"), (re.compile(r"\bRIKEN\b"), "Ree-ken"), (re.compile(r"\bWeizmann\b"), "Wize-man"), (re.compile(r"\bOzgur Ozel\b"), "Erz-gur Er-zel"), (re.compile(r"\bHung Cao\b"), "Hung Cow"), (re.compile(r"\bSaint-Gobain\b"), "San Go-ban"), (re.compile(r"\bDouglass\b"), "Dug-luss"), (re.compile(r"\bGreenoaks\b"), "Green-oaks"), (re.compile(r"\bAnthropic", re.I), "An-thropic"), (re.compile(r"\brobo-?taxi", re.I), "robo-taxi"), (re.compile(r"\bDouai\b"), "Doo-ay"), (re.compile(r"\bDelhaize\b"), "Del-haze"), (re.compile(r"\bOVHcloud\b"), "O V H cloud"), (re.compile(r"\beMudhra\b"), "ee-Mudra"), (re.compile(r"\bLiteLLM\b"), "Lite L L M"), (re.compile(r"\bIndyke\b"), "In-dike"), (re.compile(r"\bPokke\b"), "Pock-keh"), (re.compile(r"\bPROLED XDR\b"), "Pro O L E D X D R"), (re.compile(r"\bQwen\b"), "Chwen"), (re.compile(r"\bBr\u010dko\b"), "Burch-ko"), (re.compile(r"\bHuachuca\b"), "Wah-choo-kah"), (re.compile(r"\bSohlberg\b"), "Sole-berg"), (re.compile(r"\bHe Ziqi\b"), "Huh Dzuh-chee"), (re.compile(r"\bStoughton\b"), "Stow-tun"), (re.compile(r"\bKhasab\b"), "Kha-sahb"), (re.compile(r"\bChouinard\b"), "Shwee-nard"), (re.compile(r"\bNawrocki\b"), "Nah-rots-kee"), (re.compile(r"\bBundibugyo\b"), "Boon-dee-boog-yo"), (re.compile(r"\bBeilock\b"), "Buy-lock"), (re.compile(r"\bHidari\b"), "Hee-dah-ree"), (re.compile(r"\bKardashev\b"), "Kar-da-shev"), (re.compile(r"\bJunova\b"), "Joo-no-va"), (re.compile(r"\bKuaishou\b"), "Kwai-show"), (re.compile(r"\bHolownia\b"), "Ho-wov-nya"), (re.compile(r"\bKosiniak-Kamysz\b"), "Ko-shin-yak Ka-mish"), (re.compile(r"\bSwieczkowski\b"), "Shvyench-kov-skee"), (re.compile(r"\bKorwin-Piotrowska\b"), "Kor-veen Pyo-trov-ska"), (re.compile(r"\bDubuque\b"), "Duh-byook"), (re.compile(r"\bSalina\b"), "Suh-lie-nuh"), (re.compile(r"\bAraghchi\b"), "Ah-rahg-chee"), (re.compile(r"\bBosak\b"), "Bo-sock"), (re.compile(r"\bRazem\b"), "Rah-zem"), (re.compile(r"\bFourier\b"), "Foo-ree-ay"), (re.compile(r"\bPorte de Charenton\b"), "Port duh Sha-ron-tone"), (re.compile(r"\bGen Z regelt\b"), "Gen Z ray-gelt"), (re.compile(r"\bSMLib\b"), "S M Lib"), (re.compile(r"\bQuerna\b"), "Kwer-nuh"), (re.compile(r"\bPalazzolo\b"), "Pal-uh-zoh-lo"), (re.compile(r"\bChainalysis\b"), "Chain-alysis"), (re.compile(r"\bLa Plaine\b"), "La Plen"), (re.compile(r"\blevelsio\b"), "levels I O"), (re.compile(r"\bGayles\b"), "Gales"), (re.compile(r"\bSchwalb\b"), "Shwalb"), (re.compile(r"\bMojtaba\b"), "Moj-tah-bah"), (re.compile(r"\bFebres\b"), "Feb-ress"), (re.compile(r"\bDracut\b"), "Dray-cut"), (re.compile(r"\bKentintton\b"), "Ken-tin-ton"), (re.compile(r"\bMeroe\b"), "Meh-ro-ee"), (re.compile(r"\bTraderTraitor\b"), "Trader Traitor"), (re.compile(r"\bZeil\b"), "Tsile"), (re.compile(r"\bRamlila Maidan\b"), "Ram-lee-la May-dahn"), (re.compile(r"\bkimmonismus\b"), "kim-mon-iss-mus"), (re.compile(r"\bCremieux\b"), "Crem-yuh"), (re.compile(r"\bBybit\b"), "By-bit"), (re.compile(r"\bOleshky\b"), "Oh-lesh-kee"), (re.compile(r"\bNakilat\b"), "Nah-kee-laht"), (re.compile(r"\bAl Mayeda\b"), "Al My-ee-dah"), (re.compile(r"\bVucic\b"), "Voo-chitch"), (re.compile(r"\bFrimpong\b"), "Frim-pong"), (re.compile(r"\bteortaxes\b"), "tee-or-taxes"), (re.compile(r"\bmemetic sisyphus\b"), "meh-meh-tic sis-ih-fus"), (re.compile(r"\bMamdani\b"), "Mahm-dah-nee"), (re.compile(r"\bRezaei\b"), "Reh-zah-ee"), (re.compile(r"\bEl-Sayed\b"), "El Sah-yed"), (re.compile(r"\bAlmgren\b"), "Alm-gren"), (re.compile(r"\bChepkirui\b"), "Chep-kee-roo-ee"), (re.compile(r"\bYemaneberhan\b"), "Yeh-mah-neh-ber-hahn"), (re.compile(r"\bObiri\b"), "Oh-bee-ree"), (re.compile(r"\bShirka\b"), "Sheer-kah"), (re.compile(r"\bMurasu\b"), "Moo-rah-soo"), (re.compile(r"\bVerzini\b"), "Ver-zee-nee"), (re.compile(r"\bClough\b"), "Cluff"), (re.compile(r"\bRentokil\b"), "Rento-kill"), (re.compile(r"\bPeltola\b"), "Pel-toe-la"), (re.compile(r"\bEleuthera\b"), "Eh-loo-ther-ah"), (re.compile(r"\bPolisario\b"), "Po-lee-sah-ree-oh"), (re.compile(r"\bNorvell\b"), "Nor-vell"), (re.compile(r"\bGlisson\b"), "Gliss-un"), (re.compile(r"\bGuterres\b"), "Goo-TEH-resh"), (re.compile(r"\bDe Wever\b"), "Duh Vay-ver"), (re.compile(r"\bTaiz\b"), "Tah-iz"), (re.compile(r"\bArchuleta\b"), "Ar-choo-let-ah"), (re.compile(r"\bPagosa\b"), "Puh-go-sah"), (re.compile(r"\bEst\u00e9e Lauder\b"), "Ess-tay Lauder"), (re.compile(r"\bOmarchy\b"), "Oh-mar-key"), (re.compile(r"\bC3RB3R\b"), "Ser-ber"), (re.compile(r"\bGadelha\b"), "Gah-del-ya"), (re.compile(r"\bIzium\b"), "Ee-zyoom"), (re.compile(r"\bSabcobel\b"), "Sab-co-bel"), (re.compile(r"\bPiedra\b"), "Pee-ay-drah"), (re.compile(r"\bBushby\b"), "Bush-bee"), (re.compile(r"\bDari\u00e9n\b"), "Dah-ree-en"), (re.compile(r"\bLumentum\b"), "Loo-men-tum"), (re.compile(r"\bFilgueiras\b"), "Fil-gay-rus"), (re.compile(r"\bPezeshkian\b"), "Peh-zesh-kee-ahn"), (re.compile(r"\bBaghaei\b"), "Bah-gah-ee"), (re.compile(r"\bKhamenei\b"), "Kha-meh-nay"), (re.compile(r"\bMrauk-U\b"), "Mrauk-oo"), (re.compile(r"\bLoikaw\b"), "Loy-kaw"), (re.compile(r"\bRakhine\b"), "Ruh-kine"), (re.compile(r"\bChuvakin\b"), "Choo-vah-kin"), (re.compile(r"\bInovio\b"), "In-oh-vee-oh"), (re.compile(r"\bEffingham\b"), "Eff-ing-ham"), (re.compile(r"\bKomyshuvakha\b"), "Ko-mee-shoo-vah-kha"), (re.compile(r"\bZaporizhzhia\b"), "Zah-po-reezh-zhyah"), (re.compile(r"\bVideostrong\b"), "Video-strong"), (re.compile(r"\bVrountas\b"), "Vroon-tus"), (re.compile(r"\bRiney\b"), "Rye-nee"), (re.compile(r"\bArgote\b"), "Ar-go-tay"), (re.compile(r"\bKerrville\b"), "Ker-vill"), (re.compile(r"\bMonville\b"), "Mon-vill"), (re.compile(r"\bTernus\b"), "Ter-nus"), (re.compile(r"\bMECOOL\b"), "Me-cool"), (re.compile(r"\bWeissmann\b"), "Wice-man"), (re.compile(r"\bCreegan\b"), "Kree-gun"), (re.compile(r"\bQeshm\b"), "Keshm"), (re.compile(r"\bYaroslavl\b"), "Yah-ro-slah-vul"), (re.compile(r"\bKrentsel\b"), "Krent-sel"), (re.compile(r"\bHYBE\b"), "Hybe"), (re.compile(r"\bKatseye\b"), "Cats-eye"), (re.compile(r"\bDeFilippo\b"), "Deh-fil-ip-oh"), (re.compile(r"\bSoko\b"), "So-ko"), (re.compile(r"\bBTCPay\b"), "B T C Pay"), (re.compile(r"\bRothke\b"), "Roth-key"), (re.compile(r"\bYangwang\b"), "Yahng-wahng"), (re.compile(r"\bRoemmele\b"), "Rom-uh-lee"), (re.compile(r"\bFragnesia\b"), "Frag-nee-zha"), (re.compile(r"\bPHP2Shell\b"), "P H P to Shell"), (re.compile(r"\bNode-RED\b"), "Node Red"), (re.compile(r"\bLodi\b"), "Low-dye"), (re.compile(r"\bBrayla\b"), "Bray-la"), (re.compile(r"\bEntra\b"), "En-tra"), (re.compile(r"\bEisenkot\b"), "Eye-zen-coat"), (re.compile(r"\bDnipro\b"), "Dnee-pro"), (re.compile(r"\bNavier\b"), "Nav-yay"), (re.compile(r"\bRivne\b"), "Reev-neh"), (re.compile(r"\bMostyn\b"), "Moss-tin"), (re.compile(r"\bDiLorenzo\b"), "Dee-lo-ren-zo"), (re.compile(r"\bRaffensperger\b"), "Raff-ens-per-ger"), (re.compile(r"\bFiserv\b"), "Fy-serve"), (re.compile(r"\bSununu\b"), "Suh-noo-noo"), (re.compile(r"\bPlatner\b"), "Plat-ner"), (re.compile(r"\bTalarico\b"), "Tal-uh-ree-ko"), (re.compile(r"\bHinojosa\b"), "Ee-no-ho-sah"), (re.compile(r"\bTurek\b"), "Tur-ek"), (re.compile(r"\bColom\b"), "Co-lome"), (re.compile(r"\bGhalibaf\b"), "Gah-lee-bahf"), (re.compile(r"\bMedinsky\b"), "Meh-din-skee"), (re.compile(r"\bSekoia\b"), "Seh-koy-ah"), (re.compile(r"\bAyotte\b"), "Eye-ot"), (re.compile(r"\bJakhiwal\b"), "Jock-ee-vahl"), (re.compile(r"\bPunawal\b"), "Poon-ah-vahl"), (re.compile(r"\bUmarpura\b"), "Oo-mar-poo-rah"), (re.compile(r"\bKaur\b"), "Kore"), (re.compile(r"\bSprouse\b"), "Sprowss"), (re.compile(r"\bGoodlander\b"), "Good-lander"), (re.compile(r"\bHyde-Smith\b"), "Hide Smith"), (re.compile(r"\bLundgren\b"), "Lund-gren"), (re.compile(r"\bMusandam\b"), "Moo-san-dam"), (re.compile(r"\bWordfence\b"), "Word-fence"), (re.compile(r"\bHeinemeier\b"), "Hi-neh-my-er"), (re.compile(r"\bChenghong\b"), "Cheng-hong"), (re.compile(r"\bYiliang\b"), "Yee-lyahng"), (re.compile(r"\bIsbell\b"), "Iz-bel"), (re.compile(r"\bmSecure\b"), "M Secure"), (re.compile(r"\bmSeven\b"), "M Seven"), (re.compile(r"\bRudenko\b"), "Roo-den-ko"), (re.compile(r"\bAmdocs\b"), "Am-docs"), (re.compile(r"\bScalise\b"), "Skuh-leese"), (re.compile(r"\bPuente\b"), "Pwen-tay"), (re.compile(r"\bCuerpo\b"), "Kwer-po"), (re.compile(r"\bMawakana\b"), "Mah-wah-kah-nah"), (re.compile(r"\bTekedra\b"), "Teh-keh-drah"), (re.compile(r"\bLiot Hill\b"), "Lee-oh Hill"), (re.compile(r"\bTula-Tu\b"), "Too-lah Too"), (re.compile(r"\bRose-Tu\b"), "Rose Too"), (re.compile(r"\bHy4\b"), "H Y four"), (re.compile(r"\bSWE-2\b"), "S W E two"), (re.compile(r"\bPashinyan\b"), "Pah-shin-yahn"), (re.compile(r"\bMasadykov\b"), "Mah-sah-dee-kov"), (re.compile(r"\bHeilman\b"), "Hile-man"), (re.compile(r"\bLainhart\b"), "Lane-hart"), (re.compile(r"\bMacee\b"), "May-see"), (re.compile(r"\bUlysses\b"), "You-liss-eez"), (re.compile(r"\bGorham\b"), "Gor-um"), (re.compile(r"\bShelburne\b"), "Shel-burn"), (re.compile(r"\bVisegrad24\b"), "Vish-eh-grad twenty-four"), (re.compile(r"\bAl\-Nassr\b"), "Al Nasser"), (re.compile(r"\bSottiaux\b"), "So-tee-oh"), (re.compile(r"\bBitdefender\b"), "Bit-defender"), (re.compile(r"\bAppLovin\b"), "App-Lovin"), (re.compile(r"\bYerevan\b"), "Yeh-reh-vahn"), (re.compile(r"\bNIKKE\b"), "Nikkie"), (re.compile(r"\bPagham\b"), "Pag-um"), (re.compile(r"\bRatcliffe\b"), "Rat-cliff"), (re.compile(r"\bD H H\b"), "D. H. H."), (re.compile(r"\bMassie\b"), "Mass-ee"), (re.compile(r"\bCWPdoor\b"), "C W P door"), (re.compile(r"\bcwpsrv\b", re.I), "C W P serve"), (re.compile(r"\bPlovdiv\b"), "Plov-div"), (re.compile(r"\bQiAnXin\b"), "Chee-ahn-shin"), (re.compile(r"\bOobah\b"), "Oo-bah"), (re.compile(r"\bAGLT\b"), "A G L T"), (re.compile(r"\bChong Pang\b"), "Chong Pang"), (re.compile(r"\bYoani\b"), "Yo-ah-nee"), (re.compile(r"\bSánchez\b"), "San-chez"), (re.compile(r"\bSanchez\b"), "San-chez"), (re.compile(r"\b14ymedio\b", re.I), "fourteen y medio"), (re.compile(r"\bFourteen Y Medio\b"), "fourteen y medio"), (re.compile(r"\bDhillon\b"), "Dill-on"), (re.compile(r"\bHarmeet\b"), "Har-meet"), (re.compile(r"\bGippsland\b"), "Gips-land"), (re.compile(r"\bSmadja\b"), "Smad-yah"), (re.compile(r"\bTruffleHog\b"), "Truffle Hog"), (re.compile(r"\bTruffle Security\b"), "Truffle Security"), (re.compile(r"\bKutryk\b"), "Koo-trick"), (re.compile(r"\bMenon\b"), "Meh-non"), (re.compile(r"\bIROSA\b"), "Eye-ROH-sah"), (re.compile(r"\bPeña\b"), "Peh-nyah"), (re.compile(r"\bPena\b"), "Peh-nyah"), (re.compile(r"\bUeno\b"), "Oo-eh-no"), (re.compile(r"\bMicheál\b"), "Mee-hawl"), (re.compile(r"\bMicheal Martin\b"), "Mee-hawl Martin"), (re.compile(r"\bAlliana\b"), "Ah-lee-ah-nah"), (re.compile(r"\bDonnybrook\b"), "Donny-brook"), (re.compile(r"\bNithya\b"), "NITH-yah"), (re.compile(r"\bRaman\b"), "RAH-mahn"), (re.compile(r"\bParag\b"), "PAH-rahg"), (re.compile(r"\bAgrawal\b"), "AH-grah-wahl"), (re.compile(r"\bsshole\b", re.I), "S S hole"), (re.compile(r"\bOzgun\b"), "Oz-gun"), (re.compile(r"\bKultekin\b"), "Kul-teh-kin"), (re.compile(r"\bDundreggan\b"), "Dun-DREG-un"), (re.compile(r"\bCheesbrough\b"), "Cheese-bruh"), (re.compile(r"\bAin\b"), "Ahn"), (re.compile(r"\bShakahola\b"), "Shah-kah-HO-lah"), (re.compile(r"\bMochache\b"), "Mo-CHAH-chay"), (re.compile(r"\bWeizman\b"), "Vites-mahn"), (re.compile(r"\bvon Randow\b"), "von RAN-doh"), (re.compile(r"\bAnduril\b"), "AN-doo-ril"), (re.compile(r"\bLetterboxd\b"), "Letter-boxed"), (re.compile(r"\bPlex2Shell\b"), "Plex to Shell"), (re.compile(r"\bSouthwark\b"), "Suth-urk"), (re.compile(r"\bNajib\b"), "Nah-jeeb"), (re.compile(r"\bRazak\b"), "Rah-zak"), (re.compile(r"\bKajang\b"), "Kah-jahng"), (re.compile(r"\bJeffries\b"), "Jeff-rees"), (re.compile(r"\bHakeem\b"), "Huh-keem"), (re.compile(r"\bWiles\b"), "Wiles"), (re.compile(r"\bGrieco\b"), "Gree-ko"), (re.compile(r"\bRicketts\b"), "Rick-its"), (re.compile(r"\bBarracuda\b"), "Bear-uh-koo-duh"), (re.compile(r"\bwatchTowr\b", re.I), "watch-tower"), (re.compile(r"\bBlount\b"), "Blunt"), (re.compile(r"\bLent\b"), "Lont"), (re.compile(r"\bQuiñones\b"), "Keen-yo-ness"), (re.compile(r"\bSybiha\b"), "Sih-bee-hah"), (re.compile(r"\bMurati\b"), "Moo-rah-tee"), (re.compile(r"\bOromia\b"), "Oh-ro-mee-ah"), (re.compile(r"\bantirez\b"), "anti-rez"), (re.compile(r"\bRedis\b"), "Red-iss"), (re.compile(r"\bCatania\b"), "Ca-tahn-ya"), (re.compile(r"\bDruridge\b"), "Drew-ridge"), (re.compile(r"\bSanfilippo\b"), "San-fee-leep-po"), (re.compile(r"\bQiulae\b"), "Kyoo-lay"), (re.compile(r"\bLucyvale\b"), "Loose-ee-vale"), (re.compile(r"\bZhytomyr\b"), "Zhit-oh-meer"), (re.compile(r"\bKlitschko\b"), "Klich-ko"), (re.compile(r"\bKraków\b"), "Krah-koof"), (re.compile(r"\bKrakow\b"), "Krah-koof"), (re.compile(r"\bApiiro\b"), "Ah-peer-oh"), (re.compile(r"\bGronk\b"), "Gronk"), (re.compile(r"\bKierwiński\b"), "Kyer-vin-skee"), (re.compile(r"\bKierwinski\b"), "Kyer-vin-skee"), (re.compile(r"\bKlęczar\b"), "Kwen-char"), (re.compile(r"\bArkéa\b"), "Ar-kay-ah"), (re.compile(r"\bArkea\b"), "Ar-kay-ah"), (re.compile(r"\bSowersby\b"), "Sow-erz-bee"), (re.compile(r"\bWladyslaw\b"), "Vwah-dih-swahv"), (re.compile(r"\bInria\b"), "In-ree-ah"), (re.compile(r"\bLeicestershire\b"), "Lester-sheer"), (re.compile(r"\bSanaa\b"), "Suh-nah"), (re.compile(r"\bTiangong\b"), "Tyan-gong"), (re.compile(r"\bGadi\b"), "Gah-dee"), (re.compile(r"\bpicokelvins?\b", re.I), "pee-ko-kelvin"), (re.compile(r"\bJask\b"), "Jahsk"), (re.compile(r"\bHegseth\b"), "HEG-seth"), (re.compile(r"\bHuang\b"), "Hwang"), (re.compile(r"\bKulik\b"), "KOO-leek"), (re.compile(r"\bWorkOS\b"), "Work O S"), (re.compile(r"\bARTEX\b"), "AR-tex"), (re.compile(r"\bCarbert\b"), "Car-bert"), (re.compile(r"\bZiyaire\b"), "Zy-air"), (re.compile(r"\bMcCaysville\b"), "Mick-Cays-ville"), (re.compile(r"\bFederighi\b"), "Fed-uh-REE-ghee"), (re.compile(r"\bOnePWR\b"), "One Power"), (re.compile(r"\bCimberley\b"), "SIM-ber-lee"), (re.compile(r"\bBoelo\b"), "BO-eh-lo"), (re.compile(r"\bQuattroporte\b"), "Kwah-troh-POR-tay"), (re.compile(r"\bToccoa\b"), "Tuh-CO-uh"), (re.compile(r"\bOcoee\b"), "Oh-CO-ee"), (re.compile(r"\bMarkle\b"), "Mar-kul"), (re.compile(r"\bMilei\b"), "Mee-LAY"), (re.compile(r"\bAyyat\b"), "Eye-yaht"), (re.compile(r"\bFayoum\b"), "Fy-oom"), (re.compile(r"\bAswan\b"), "Ass-wahn"), (re.compile(r"\bKoyama\b"), "Koh-yah-mah"), (re.compile(r"\bNorihisa\b"), "Noh-ree-hee-sah"), (re.compile(r"\bChogori\b"), "Cho-go-ree"), (re.compile(r"\bhanbok\b"), "Hahn-bok"), (re.compile(r"\bmusl\b"), "muscle"), (re.compile(r"\bAeroparque\b"), "Ay-ro-par-kay"), (re.compile(r"\bAliaga\b"), "Ah-lee-ah-ah"), (re.compile(r"\bIzmir\b"), "Iz-meer"), (re.compile(r"\bKirishi\b"), "Kee-ree-shee"), (re.compile(r"\bKeplr\b"), "Kepler"), (re.compile(r"\bWeb3Auth\b"), "Web three Auth"), (re.compile(r"\bThani\b"), "Tah-nee"), (re.compile(r"\bAbdulrahman\b"), "Ab-dul-rah-mahn"), (re.compile(r"\bOhyama\b"), "Oh-yah-mah"), (re.compile(r"\bNovaya Gazeta\b"), "NO-vah-yah gah-ZYET-ah"), (re.compile(r"\bUmerov\b"), "Oo-MEH-rov"), (re.compile(r"\bHabas\b"), "Hah-bahsh"), (re.compile(r"\bPolitkovskaya\b"), "Po-lit-KOV-sky-ah"), (re.compile(r"\bAnticosti\b"), "An-tih-COSS-tee"), (re.compile(r"\bWadephul\b"), "VAH-deh-fool"), (re.compile(r"\bLatcham\b"), "LATCH-um"), (re.compile(r"\bRyabkov\b"), "RYAHB-kov"), (re.compile(r"\bGaluzin\b"), "Gah-LOO-zin"), (re.compile(r"\bQubole\b"), "Kyoo-bowl"), (re.compile(r"\bRakuten\b"), "RAH-koo-ten"), (re.compile(r"\bNighy\b"), "Nye"), (re.compile(r"\bAnand\b"), "Uh-NAHND"), (re.compile(r"\bNosterfield\b"), "NOSS-ter-field"), (re.compile(r"\bAstera\b"), "Uh-STEER-uh"), (re.compile(r"\bBarrot\b"), "Bah-ROH"), (re.compile(r"\bShahid Kaveh\b"), "Shah-HEED Kah-VEH"), (re.compile(r"\bCosgrave\b"), "COZ-grave"), (re.compile(r"\bAgiBot\b"), "AH-jee-bot"), (re.compile(r"\bNitschke\b"), "NITCH-kee"), (re.compile(r"\bMoze\b"), "Mohz"), (re.compile(r"\bMerz\b"), "Mairts"), (re.compile(r"\bErdogan\b"), "AIR-doh-wahn"), (re.compile(r"\bNAION\b"), "nay-on"), (re.compile(r"\bBudanov\b"), "Boo-DAH-nov"), (re.compile(r"\bArakhamiya\b"), "Ah-rah-KHAH-mee-yah"), (re.compile(r"\bKostyukov\b"), "Kost-yoo-KOV"), (re.compile(r"\bMerezhko\b"), "Meh-REZH-ko"), (re.compile(r"\bAigner\b"), "AIG-ner"), (re.compile(r"\bAlcock\b"), "AL-cock"), (re.compile(r"\bWitkoff\b"), "WIT-koff"), (re.compile(r"\bRowe\b"), "Roe"), (re.compile(r"\bMonadnock\b"), "Muh-NAD-nock"), (re.compile(r"\bQantas\b"), "KWON-tuss"), (re.compile(r"\bScoble\b"), "SKOH-bul"), (re.compile(r"\bMarvell\b"), "Mar-VELL"), (re.compile(r"\bMythos\b"), "MY-thos"), (re.compile(r"\bYambol\b"), "YAM-bol"), (re.compile(r"\bTrakia\b"), "TRAH-kee-ah"), (re.compile(r"\bSaraya\b"), "Sah-RYE-ah"), (re.compile(r"\bmattyp\b"), "matty P"), (re.compile(r"\bLakenheath\b"), "LAKE-en-heath"), (re.compile(r"\bMohajeri\b"), "Mo-hah-jeh-REE"), (re.compile(r"\bal-Saadi\b"), "al-SAH-dee"), (re.compile(r"\bal-Hassani\b"), "al-hah-SAH-nee"), (re.compile(r"\bKata'ib Hizballah\b"), "KAH-tah-ib Hez-bah-LAH"), (re.compile(r"\bPfluger\b"), "FLOO-ger"), (re.compile(r"\bAnnautaq\b"), "ah-NOW-tuk"), (re.compile(r"\bAnniskett\b"), "AN-iss-ket"), (re.compile(r"\bFischbach\b"), "FISH-bahk"), (re.compile(r"\bInupiaq\b"), "Ih-NOO-pee-ak"), (re.compile(r"\bUki\b"), "OO-kee"), (re.compile(r"\bLhasa Apso\b"), "LAH-sah AP-so"), (re.compile(r"\bOjai\b"), "OH-hi"), (re.compile(r"\bEksteen\b"), "ECK-steen"), (re.compile(r"\bIntrator\b"), "IN-tray-ter"), (re.compile(r"\bWachtell\b"), "WOK-tell"), (re.compile(r"\bMiotti\b"), "mee-OH-tee"), (re.compile(r"\bGrynkewich\b"), "GRIN-keh-vitch"), (re.compile(r"\bMacGregor\b"), "Mac-GREG-er"), (re.compile(r"\bCiolfi\b"), "CHOLE-fee"), (re.compile(r"\bMayadeen\b"), "Mah-yah-DEEN"), (re.compile(r"\bAntalya\b"), "An-TAHL-yah"), (re.compile(r"\bLIHEAP\b"), "LIE-heep"), (re.compile(r"\bAlbanese\b"), "Al-buh-NEE-zee"), (re.compile(r"\bAble2Shell\b"), "Able to Shell"), (re.compile(r"\bSarris\b"), "SAIR-iss"), (re.compile(r"\bcsoandy\b"), "C S O Andy"), (re.compile(r"\bBeriont\b"), "BEH-ree-ont"), (re.compile(r"\bGuillain-Barr\u00e9\b"), "Ghee-YAN Bah-RAY"), (re.compile(r"\bBryn Mawr\b"), "Brin Mar"), (re.compile(r"\bkratom\b", re.I), "KRAY-tum"), (re.compile(r"\bDarchiev\b"), "Dar-CHEE-ev"), (re.compile(r"\bXen Orchestra\b"), "Zen Orchestra"), (re.compile(r"\bVates\b"), "Vahts"), (re.compile(r"\bApptronik\b"), "App-TRON-ik"), (re.compile(r"\bHouthis\b"), "HOO-thees"), (re.compile(r"\bHouthi\b"), "HOO-thee"), (re.compile(r"\bScharf\b"), "Sharf"), (re.compile(r"\bHuminick\b"), "HUM-in-ick"), (re.compile(r"\bLoranger\b"), "Lor-AN-jer"), (re.compile(r"\bPosobiec\b"), "Poe-SO-bee-ek"), (re.compile(r"\bAlphaGenome\b"), "Alpha Genome"), (re.compile(r"\bNebius\b"), "neh-BEE-us"), (re.compile(r"\bGibran\b"), "GIB-ron"), (re.compile(r"\bRakabuming\b"), "Rah-kah-BOO-ming"), (re.compile(r"\bPrabowo\b"), "Prah-BOH-woh"), (re.compile(r"\bKostiantynivka\b"), "Kost-yan-TEE-niv-ka"), (re.compile(r"\bMassabesic\b"), "Mass-uh-BEE-sick"), (re.compile(r"\bFilmLadd\b"), "Film Ladd"), (re.compile(r"\bLisa Su\b"), "Lisa Soo"), (re.compile(r"\bKhan Younis\b"), "Kahn YOO-nis"), (re.compile(r"\bAlsobrooks\b"), "AL-so-brooks"), (re.compile(r"\bBonsignore\b"), "Bon-sin-YOR-ee"), (re.compile(r"\bGootloader\b"), "Goot-loader"), (re.compile(r"\bMaggiore\b"), "Ma-JOR-ee"), (re.compile(r"\bMayol\b"), "My-OLE"), (re.compile(r"\bTigani\b"), "tih-GAH-nee"), (re.compile(r"\bSirik\b"), "SEER-ik"), (re.compile(r"\bLamanna\b"), "luh-MAN-uh"), (re.compile(r"\bEnea\b"), "eh-NAY-ah"), (re.compile(r"\bTethys\b"), "TEE-thiss"), (re.compile(r"\bDione\b"), "die-OH-nee"), (re.compile(r"\bCardenas\b"), "CAR-deh-nahs"), (re.compile(r"\bIter Intellectus\b"), "EE-ter in-tel-ECK-tus"), (re.compile(r"\bSynopsys\b"), "SIN-op-sis"), (re.compile(r"\bFecteau\b"), "FECK-toe"), (re.compile(r"\bGaia\b"), "GUY-uh"), (re.compile(r"\bGramling\b"), "GRAM-ling"), (re.compile(r"\bMacwaters\b"), "Mac-WAH-ters"), (re.compile(r"\bModine\b"), "Mo-DEEN"), (re.compile(r"\bmenhaden\b", re.I), "men-HAY-den"), (re.compile(r"\bBrevard\b"), "breh-VARD"), (re.compile(r"\bOgunquit\b"), "oh-GUN-kwit"), (re.compile(r"\bChiclayo\b"), "chee-CLY-oh"), (re.compile(r"\bTrezor\b"), "TREZ-or"), (re.compile(r"\bCryptoBilis\b"), "Crypto Billis"), (re.compile(r"\bStarbase\b"), "Star-base"), (re.compile(r"\bAgamenticus\b"), "Ag-uh-MEN-tih-cus"), (re.compile(r"\bZaña\b"), "ZAHN-yah"), (re.compile(r"\bKreiss\b"), "Krice"), (re.compile(r"\bGrohoski\b"), "gro-HOSS-kee"), (re.compile(r"\bJefferds\b"), "JEFF-erds"), (re.compile(r"\bBelgorod\b"), "BYEL-go-rod"), (re.compile(r"\bLuvdoku\b"), "Luv-DOH-koo"), (re.compile(r"\bOlang\b"), "OH-lahng"), (re.compile(r"\bRaqiq\b"), "Rah-KEEK"), (re.compile(r"\bFlightradar\b"), "Flight radar"), (re.compile(r"\bYegen\b"), "YEH-gen"), (re.compile(r"\bRene Haas\b"), "Reh-NAY Hahss"), (re.compile(r"\bAmodei\b"), "Ah-mo-DAY"), (re.compile(r"\bTancredi\b"), "Tan-CRED-ee"), (re.compile(r"\bAntje Duvekot\b"), "AHN-tyeh DOO-veh-kot"), (re.compile(r"\bAikido\b"), "EYE-kee-doh"), (re.compile(r"\bD[íi]az-Canel\b"), "DEE-ahs kah-NEL"), (re.compile(r"\bBioUrja\b"), "Bio OOR-jah"), (re.compile(r"\bRadev\b"), "RAH-dev"), (re.compile(r"\bL[üu]tke\b"), "LOOT-kuh"), (re.compile(r"\bUnrealIRCd\b"), "Unreal I R C D"), (re.compile(r"\bARTEX\b"), "AR-tex"), (re.compile(r"\bTamim\b"), "tah-MEEM"), (re.compile(r"\bStiell\b"), "Steel"), (re.compile(r"\bKomsomolets\b"), "Kom-so-MOL-ets"), (re.compile(r"\bMoskovsky\b"), "Mos-KOV-skee"), (re.compile(r"\bHoobastank\b"), "HOO-buh-stank"), (re.compile(r"\bLeiden\b"), "LIE-den"), (re.compile(r"\bUst-Luga\b"), "Oost LOO-gah"), (re.compile(r"\bVilitha\b"), "vih-LEE-thuh"), (re.compile(r"\bMorlockP\b"), "Morlock P"), (re.compile(r"\bpitdesi\b"), "pit-DAY-see"), (re.compile(r"\bMohnot\b"), "MOH-not"), (re.compile(r"\bAkhtubinsk\b"), "Akh-TOO-binsk"), (re.compile(r"\bKleinbach\b"), "KLINE-bock"), (re.compile(r"\bal-Mawasi\b"), "al-mah-WAH-see"), (re.compile(r"\bChillemi\b"), "kih-LEM-ee"), (re.compile(r"\bMulaney\b"), "muh-LAY-nee"), (re.compile(r"\bAbu Younis\b"), "AH-boo YOO-nis"), (re.compile(r"\bArad\b"), "ah-RAHD"), (re.compile(r"\bKaycee\b"), "KAY-see"), (re.compile(r"\bSulina\b"), "Soo-LEE-nah"), (re.compile(r"\bNiculescu\b"), "Nee-koo-LESS-koo"), (re.compile(r"\bDhubab\b"), "Thoo-BAHB"), (re.compile(r"\bBab el-Mandeb\b"), "Bab el-MAN-deb"), (re.compile(r"\bRiffa\b"), "RIF-fah"), (re.compile(r"\bGruters\b"), "GROO-ters"), (re.compile(r"\bCrosbie\b"), "CROSS-bee"), (re.compile(r"\bLaubacher\b"), "LAU-bah-ker"), (re.compile(r"\bBoebert\b"), "BO-bert"), (re.compile(r"\bSterban\b"), "STER-ban"), (re.compile(r"\bLetna\b"), "LET-nah"), (re.compile(r"\bBabis\b"), "BAH-bish"), (re.compile(r"\bJernite\b"), "jer-NEET"), (re.compile(r"\bRichmond-Watson\b"), "Richmond Watson"), (re.compile(r"\bBeihang\b"), "BAY-hahng"), (re.compile(r"\bDetangle\b"), "Dee-tangle"), (re.compile(r"\bTune-Yards\b"), "Tune Yards"), (re.compile(r"\bVenables\b"), "VEN-uh-bulls"), (re.compile(r"\bMimecast\b"), "MIME-cast"), (re.compile(r"\bPicturesFoIder\b"), "Pictures Folder"), (re.compile(r"\bSybiha\b"), "SIH-bih-hah"), (re.compile(r"\bKarak\b"), "KAH-rak"), (re.compile(r"\bGarante\b"), "gah-RAHN-tay"), (re.compile(r"\bMezzano\b"), "med-ZAH-no"), (re.compile(r"\bAmarillo\b"), "Am-uh-RILL-oh"), (re.compile(r"\bRaddatz\b"), "RAD-its"), (re.compile(r"\bLucier-Pike\b"), "LOO-see-ay Pike"), (re.compile(r"\bShenzhen\b"), "SHEN-jen"), (re.compile(r"\bTatarstan\b"), "Tah-tar-STAHN"), (re.compile(r"\bKingfield\b"), "King-field"), (re.compile(r"\bHains Point\b"), "Haynes Point"), (re.compile(r"\bJahmyr\b"), "JAH-meer"), (re.compile(r"\bMegaspeed\b"), "Mega-speed"), (re.compile(r"\bM S A D\b"), "M. S. A. D."), (re.compile(r"\bKaseya\b"), "kah-SAY-ah"), (re.compile(r"\bPucallpa\b"), "poo-KAI-pah"), (re.compile(r"\bUcayali\b"), "oo-kah-YAH-lee"), (re.compile(r"\bCusco\b"), "KOOS-ko"), (re.compile(r"\bXania Monet\b"), "ZAH-nee-ah mo-NAY"), (re.compile(r"\bAtreides\b"), "uh-TRAY-deez"), (re.compile(r"\bAltimeter\b"), "al-TIM-eh-ter"), (re.compile(r"\bNeckarsulm\b"), "NECK-ar-zoolm"), (re.compile(r"\bRutte\b"), "RUT-uh"), (re.compile(r"\bEl Hierro\b"), "el YEH-ro"), (re.compile(r"\bPorto Alegre\b"), "POR-too ah-LEG-ree"), (re.compile(r"\bJoaquim\b"), "zhwah-KEEM"), (re.compile(r"\bEstevão\b"), "esh-teh-VOWN"), (re.compile(r"\bBras[íi]lia\b"), "brah-ZEEL-yah"), (re.compile(r"\bAbrego\b"), "AH-breh-go"), (re.compile(r"\bLuxor\b"), "LUCK-sor"), (re.compile(r"\bPattinson\b"), "PAT-in-sun"), (re.compile(r"\bMauritania\b"), "Mor-ih-TAY-nee-ah"), (re.compile(r"\bPacifica\b"), "puh-SIF-ih-kuh"), (re.compile(r"\bCoreX\b"), "Core X"), (re.compile(r"\besrtweet\b"), "E S R tweet"), (re.compile(r"\bMaileva\b"), "my-LAY-vah"), (re.compile(r"\bThreod\b"), "THREE-odd"), (re.compile(r"\bViimsi\b"), "VEEM-see"), (re.compile(r"\bMichal\b"), "MEE-kahl"), (re.compile(r"\bSANSAR\b"), "SAN-sar"), (re.compile(r"\bSwissquote\b"), "Swiss-quote"), (re.compile(r"\bTisch\b"), "Tish"), (re.compile(r"\bQu[ée]becor\b"), "Kay-beck-or"), (re.compile(r"\bG[öo]del\b"), "GUR-dul"), (re.compile(r"\bvon Plato\b"), "fon PLAH-toe"), (re.compile(r"\bMoosavi\b"), "moo-SAH-vee"), (re.compile(r"\bCoos County\b"), "KO-oss County"), (re.compile(r"\bRaye\b"), "Ray"), (re.compile(r"\bKalshi\b"), "KAL-shee"), (re.compile(r"\bLoup\b"), "Loop"), (re.compile(r"\bNatanz\b"), "nah-TAHNZ"), (re.compile(r"\bFordow\b"), "for-DOE"), (re.compile(r"\bTrung Phan\b"), "Trung Fahn"), (re.compile(r"\bPeskov\b"), "PESS-kov"), (re.compile(r"\bHamkins\b"), "HAM-kins"), (re.compile(r"\bVilleneuve\b"), "Vil-NUV"), (re.compile(r"\bVrabel\b"), "VRAY-bul"), (re.compile(r"\bJepchirchir\b"), "jep-CHEER-cheer"), (re.compile(r"\bCuritiba\b"), "koo-ree-CHEE-bah"), (re.compile(r"\bAsharq\b"), "ah-SHARK"), (re.compile(r"\bMETR\b"), "Meter"), (re.compile(r"\bTransluce\b"), "trans-LOOSE"), (re.compile(r"\bRobson Luiz\b"), "ROB-son loo-EES"), (re.compile(r"\bUshakov\b"), "oo-SHAH-kov"), (re.compile(r"\bAden\b"), "AH-den"), (re.compile(r"\bZoox\b"), "Zooks"), (re.compile(r"\bBonta\b"), "BON-tah"), (re.compile(r"\bTruist\b"), "TROO-ist"), (re.compile(r"\bsemaglutide\b", re.I), "sem-uh-GLOO-tide"), (re.compile(r"\btirzepatide\b", re.I), "teer-ZEP-uh-tide"), (re.compile(r"\bCoben\b"), "KOH-ben"), (re.compile(r"\bDuxbury\b"), "DUCKS-berry"), (re.compile(r"\bQwen4"), "Chwen 4"), (re.compile(r"\bAnutin\b"), "ah-NOO-tin"), (re.compile(r"\bChamath\b"), "CHAH-muth"), (re.compile(r"\bPalihapitiya\b"), "pah-lee-hah-PIT-ee-yah"), (re.compile(r"\bHetzner\b"), "HETS-ner"), (re.compile(r"\bWinnipesaukee\b"), "win-uh-puh-SAW-kee"), (re.compile(r"\bOptimizely\b"), "Optimize-lee"), (re.compile(r"\bKhlynovskiy\b"), "klih-NOV-skee"), (re.compile(r"\bJava4Shell\b"), "Java for Shell"), (re.compile(r"\bJassy\b"), "JASS-ee"), (re.compile(r"\b007\b"), "double-oh-seven"), (re.compile(r"\bCalif\b"), "Cal-iff"), (re.compile(r"\bMcPhail\b"), "mick-FALE"), (re.compile(r"\bEquinor\b"), "EK-wih-nor"), (re.compile(r"\bIONIQ\b"), "eye-ON-ick"), (re.compile(r"\bMu[ñn]oz\b"), "moon-YOHS"), (re.compile(r"\bWiskott-Aldrich\b"), "WISS-kot ALL-drich"), (re.compile(r"\bargvee\b"), "arg-vee"), (re.compile(r"\binteresting_aIl\b"), "interesting all"), (re.compile(r"\bTrace Woodgrains\b"), "Trace Wood-grains"), (re.compile(r"\bScanlan\b"), "SCAN-lun"), (re.compile(r"\bRzeczpospolita\b"), "zheh-chpos-POH-lee-tah"), (re.compile(r"\bGleiwitz\b"), "GLY-vits"), (re.compile(r"\bSiemoniak\b"), "sheh-MON-yak"), (re.compile(r"\bRaia\b"), "RYE-uh"), (re.compile(r"\bEggStreme\b"), "Egg Stream"), (re.compile(r"\bIterIntellectus\b"), "Iter Intellectus"), (re.compile(r"\b[Pp]itdesi\b"), "Pit Day-see"), (re.compile(r"\bPistorius\b"), "pis-TOR-ee-us"), (re.compile(r"\bZhejiang\b"), "juh-jee-AHNG"), (re.compile(r"\bZhulian\b"), "joo-LYEN"), (re.compile(r"\bVaronis\b"), "vuh-RON-iss"), (re.compile(r"\bADNOC\b"), "ADD-nock"), (re.compile(r"\bXML-RPC\b"), "X M L R P C"), (re.compile(r"\bMalachowsky\b"), "mal-uh-KOW-skee"), (re.compile(r"\bWincapaw\b"), "WIN-cuh-paw"), (re.compile(r"\bD'Entremont\b"), "DON-truh-mont"), (re.compile(r"\b[Dd]udleya\b"), "DUD-lee-uh"), (re.compile(r"\bWhittall\b"), "WHIT-all"), (re.compile(r"\bQualys\b"), "KWAL-iss"), (re.compile(r"\bYondr\b"), "Yonder"), (re.compile(r"\bDelcy\b"), "DEL-see"), (re.compile(r"\bGofman\b"), "GOFF-man"), (re.compile(r"\bSanbornton\b"), "SAN-born-tun"), (re.compile(r"\bXChat\b"), "X Chat"), (re.compile(r"\bN-able\b"), "En-able"), (re.compile(r"\bSpamExperts\b"), "Spam Experts"), (re.compile(r"\bengineers_feed\b"), "engineers feed"), (re.compile(r"\bnginx", re.I), "engine X"), (re.compile(r"\bRohingya\b"), "Ro-HIN-juh"), (re.compile(r"\bD'iu\b"), "Dyoo"), (re.compile(r"\bHertfordshire\b"), "HART-ford-shur"), (re.compile(r"\bGatun\b"), "gah-TOON"), (re.compile(r"\bDaryl Abbas\b"), "Daryl AB-us"), (re.compile(r"\bFody's\b"), "FOE-deez"), (re.compile(r"\b25YearsAgoLive\b"), "Twenty-five Years Ago Live"), (re.compile(r"\bTownsville\b"), "TOWNZ-vill"), (re.compile(r"\battaché\b"), "at-uh-SHAY"), (re.compile(r"\bLoSapio\b"), "Low-SAP-ee-oh"), (re.compile(r"\bBerendsen\b"), "BEAR-ent-sen"), (re.compile(r"\bSouhegan\b"), "Soo-HEE-gun"), (re.compile(r"\bVolodymyr\b"), "Vo-lo-DIM-ir"), (re.compile(r"\bSynology\b"), "Sin-OL-uh-jee"), (re.compile(r"\bHIMARS\b"), "HIGH-mars"), (re.compile(r"\bTerafab\b"), "Terra-fab"), (re.compile(r"\bPodil\b"), "PO-dil"), (re.compile(r"\bWii\b"), "Wee"), (re.compile(r"\binteresting_aIl\b"), "interesting all"), (re.compile(r"\bCaixin\b"), "Tsai-sheen"), (re.compile(r"\bKhreshchatyk\b"), "Khresh-cha-tik"), (re.compile(r"\bZscaler\b"), "Zee-scaler"), (re.compile(r"\bGalliens\b"), "Gal-ee-ens"), (re.compile(r"\bDHH\b"), "D H H"), (re.compile(r"\bMeeniyan\b"), "MEEN-ee-yan"), (re.compile(r"\bPentAGI\b"), "Pent A G I"), (re.compile(r"\bHexStrike\b"), "Hex Strike"), (re.compile(r"\bNEXCOL\b"), "Nex-coll"), (re.compile(r"\bARTEX\b"), "Ar-tex"), (re.compile(r"\bSabih\b"), "sah-BEEH"), (re.compile(r"\bNafez\b"), "NAH-fez"), (re.compile(r"\bIzaguirre\b"), "ee-sah-GEER-ay"), (re.compile(r"\bTaxisnet\b"), "TAX-is-net"), (re.compile(r"\bMitsotakis\b"), "mit-so-TAH-kiss"), (re.compile(r"\bDarboe\b"), "dar-BOH"), (re.compile(r"\bOusainou\b"), "oo-SAY-noo"), (re.compile(r"\bBondi\b"), "BON-dye"), (re.compile(r"\bKenwood\b"), "Ken-wood"), (re.compile(r"\bSmotrich\b"), "SMOAT-rich"), (re.compile(r"\bOkonedo\b"), "oh-KON-eh-doe"), (re.compile(r"\bOkamato\b"), "oh-kah-MAH-toe"), (re.compile(r"\bJeon De-yeon\b"), "Jun Deh-yun"), (re.compile(r"\bLapid\b"), "lah-PEED"), (re.compile(r"\bTransnet\b"), "Trans-net"), (re.compile(r"\bEd25519\b"), "E D twenty-five five nineteen"), (re.compile(r"\bssh-keygen\b"), "S S H keygen"), (re.compile(r"\bRickwood\b"), "Rick-wood"), (re.compile(r"\bBrize Norton\b"), "Brize Norton"), (re.compile(r"\bmilvexian\b"), "mil-VEX-ee-an"), (re.compile(r"\bGanssle\b"), "GAN-sul"), (re.compile(r"\bPosidonia\b"), "poss-ih-DOH-nee-uh"), (re.compile(r"\bSokolowski\b"), "so-ko-LOW-skee"), (re.compile(r"\bLiang Jiecai\b"), "Lyahng Jyeh-tsai"), (re.compile(r"\bGaddist\b"), "GAD-ist"), (re.compile(r"\bTruslow\b"), "TRUSS-low"), (re.compile(r"\bDatadog\b"), "Data-dog"), (re.compile(r"\bAutocado\b"), "Auto-cado")]  # "ah" as in father, not an-THROP-ic
PRONUNCIATIONS += [(re.compile(r"Carro"), "CAR-oh"), (re.compile(r"Bodleian"), "BOD-lee-un"), (re.compile(r"Nscale"), "N-scale"), (re.compile(r"Clougherty"), "CLAW-er-tee"), (re.compile(r"BepiColombo"), "Beppy Colombo"), (re.compile(r"Harkaway"), "HARK-uh-way")]

PRONUNCIATIONS += [(re.compile(r"\bNowy Lipowiec\b"), "No-vee Lee-po-vyets"), (re.compile(r"\bKh-101\b"), "K H one-oh-one"), (re.compile(r"\bLviv\b"), "Luh-veev"), (re.compile(r"\bdaraxonrasib\b", re.I), "da-rax-oh-ra-sib"), (re.compile(r"\bSiau\b"), "See-ow"), (re.compile(r"\bRuby2Shell\b"), "Ruby to Shell"), (re.compile(r"\bvCenter\b"), "V Center"), (re.compile(r"\bBIG-IP\b"), "Big I P"), (re.compile(r"\bQueensryche\b"), "Queens-rike"), (re.compile(r"\bChadha\b"), "Chah-duh"), (re.compile(r"\bCapito\b"), "Cap-ih-toe"), (re.compile(r"\bSeger\b"), "See-ger")]
PRONUNCIATIONS += [(re.compile(r"\bCairncross\b"), "Kairn-cross"), (re.compile(r"\bARTEX\b"), "Ar-tex"), (re.compile(r"\bDeirdre\b"), "Deer-dra"), (re.compile(r"\biX5\b"), "i X 5"), (re.compile(r"\bLightsfest\b"), "Lights-fest"), (re.compile(r"\bHunterbrook\b"), "Hunter-brook")]
PRONUNCIATIONS += [(re.compile(r"\bMasimba\b"), "Mah-seem-bah"), (re.compile(r"\bMasenda\b"), "Mah-sen-dah"), (re.compile(r"\bAbloh\b"), "Ab-low")]
PRONUNCIATIONS += [(re.compile(r"\bAlp[öo]ge\b"), "Al-pur-geh"), (re.compile(r"\bLevent\b"), "Leh-vent"), (re.compile(r"\bRiemann\b"), "Ree-mahn"), (re.compile(r"\bHodeidah\b"), "Ho-day-dah"), (re.compile(r"\bSaada\b"), "Sah-dah"), (re.compile(r"\bNongfu\b"), "Nong-foo"), (re.compile(r"\bBazuka\b"), "Bah-zoo-kah"), (re.compile(r"\bThreatFabric\b"), "Threat Fabric"), (re.compile(r"\bSonicWall\b"), "Sonic Wall"), (re.compile(r"\bBuettner\b"), "Bet-ner"), (re.compile(r"\bMissundaztood\b"), "Misunderstood"), (re.compile(r"\bShaheen\b"), "Shah-heen"), (re.compile(r"\bMerryday\b"), "Merry-day")]
PRONUNCIATIONS += [(re.compile(r"\bBrinkema\b"), "Brink-uh-muh"), (re.compile(r"\bLeonie\b"), "Lee-oh-nee"), (re.compile(r"\bMONAI\b"), "Moe-nye"), (re.compile(r"\bScobleizer\b"), "Scoble-izer")]
PRONUNCIATIONS += [(re.compile(r"\biShowSpeed\b", re.I), "I Show Speed"), (re.compile(r"\bBerube\b"), "Bear-oo-bee"), (re.compile(r"\bFordyce\b"), "For-dice"), (re.compile(r"\bUSSF-317\b"), "U S S F three seventeen"), (re.compile(r"\bAI4\b"), "A I four"), (re.compile(r"\bAndrii\b"), "Ahn-dree")]
# Lowercase ALL-CAPS stress marks in respellings (HEG-seth -> heg-seth) so edge-tts
# does not spell the stressed syllable as letters. Letter-by-letter replacements
# (O V H, B T C Pay) are unchanged because they have no 2+ cap runs.
PRONUNCIATIONS += [(re.compile(r"\bRinderknecht\b"), "Rinder-nekt"), (re.compile(r"\bKryvyi Rih\b"), "Krih-vee Rih"), (re.compile(r"\bGuasave\b"), "Gwah-sah-veh"), (re.compile(r"\bSheinbaum\b"), "Shine-bowm"), (re.compile(r"\bMasullo\b"), "Mah-soo-lo"), (re.compile(r"\bVakil\b"), "Vah-keel"), (re.compile(r"\bGeely\b"), "Jee-lee"), (re.compile(r"\bCRISPR\b"), "crisper"), (re.compile(r"\bGpg4win\b"), "G P G for Win"), (re.compile(r"\bGnuPG\b"), "G new P G"), (re.compile(r"\bPetteri\b"), "Pet-teh-ree"), (re.compile(r"\bTenpenny\b"), "Ten-penny")]
PRONUNCIATIONS += [(re.compile(r"\bHoekstra\b"), "Hook-strah"), (re.compile(r"\bWopke\b"), "Vop-kuh"), (re.compile(r"\bMathlib\b"), "Math-lib"), (re.compile(r"\bBADBOX\b"), "Bad Box"), (re.compile(r"\bArundel\b"), "uh-Run-dul"), (re.compile(r"\bN-able\b"), "Enable"), (re.compile(r"\b\u00c9adin\b"), "Ay-din"), (re.compile(r"\bBiddeford\b"), "Bid-uh-ford")]
PRONUNCIATIONS += [(re.compile(r"\bBaltiysk\b"), "Bal-tee-isk"), (re.compile(r"\bKyivstoner\b"), "Keev-stoner"), (re.compile(r"\bSitra\b"), "Sit-rah"), (re.compile(r"\bJuffair\b"), "Juh-fair"), (re.compile(r"\bSheikh Isa\b"), "Shake Ee-sah"), (re.compile(r"\bKnaresborough\b"), "Nairz-bruh"), (re.compile(r"\bOgley\b"), "Og-lee"), (re.compile(r"\bFredette\b"), "Freh-det"), (re.compile(r"\bLeavitt\b"), "Lev-it"), (re.compile(r"\bDragos\b"), "Drah-gos")]
PRONUNCIATIONS += [(re.compile(r"\bDymer\b"), "Dih-mer"), (re.compile(r"\bKurum\b"), "Koo-room"), (re.compile(r"\bDecart\b"), "Deh-cart"), (re.compile(r"\bLeitersdorf\b"), "Lighters-dorf"), (re.compile(r"\bOrian\b"), "Or-ee-ahn"), (re.compile(r"\bMorando\b"), "Mo-ran-doe"), (re.compile(r"\bAristarchus\b"), "Air-iss-tar-kus"), (re.compile(r"\bKDDI\b"), "K D D I"), (re.compile(r"\bInfobar\b"), "Info-bar"), (re.compile(r"\bGallardo\b"), "Guy-ar-doe"), (re.compile(r"\bCoyne\b"), "Coin"), (re.compile(r"\bNovita\b"), "No-vee-tah"), (re.compile(r"\bMiniMax\b"), "Mini Max"), (re.compile(r"\bAtlasCloud\b"), "Atlas Cloud"), (re.compile(r"\bStreamLake\b"), "Stream Lake"), (re.compile(r"\bpwn\.ai\b"), "pone dot A I"), (re.compile(r"\bRoundcube\b"), "Round-cube"), (re.compile(r"\bTrainium\b"), "Train-ee-um")]
PRONUNCIATIONS += [(re.compile(r"\bMerkury\b"), "Mer-koo-ree"), (re.compile(r"\bMokha\b"), "Mo-kah"), (re.compile(r"\bCony\b"), "Coney"), (re.compile(r"\bInspur\b"), "In-spur")]
PRONUNCIATIONS += [(re.compile(r"\bPachocki\b"), "Pa-hots-kee"), (re.compile(r"\bMisrata\b"), "Mis-rah-tah"), (re.compile(r"\bSerang\b"), "Seh-rahng"), (re.compile(r"\bElrhino\b"), "El-rhino"), (re.compile(r"\bKaziranga\b"), "Kah-zee-rung-gah"), (re.compile(r"\bAssam\b"), "Ah-sahm"), (re.compile(r"\bCleverbridge\b"), "Clever-bridge"), (re.compile(r"\bVeeam\b"), "Vee-am"), (re.compile(r"\bJamf\b"), "Jamf"), (re.compile(r"\bSUSE\b"), "Soo-zuh"), (re.compile(r"\bSohier\b"), "So-heer"), (re.compile(r"\bMahesh Chandra Bora\b"), "Ma-haysh Chun-dra Bo-rah"), (re.compile(r"\bNisha\b"), "Nee-shah")]
PRONUNCIATIONS += [(re.compile(r"\bBenghazi\b"), "Ben-gah-zee"), (re.compile(r"\bAscalon\b"), "Ass-kuh-lon"), (re.compile(r"\bWacom\b"), "Wah-com"), (re.compile(r"\bNobutaka Ide\b"), "No-boo-tah-kah Ee-day"), (re.compile(r"\bWolbachia\b"), "Wol-bah-kee-uh"), (re.compile(r"\bBelo Horizonte\b"), "Beh-lo Or-ee-zon-chee"), (re.compile(r"\bchikungunya\b", re.I), "chick-un-gun-yah"), (re.compile(r"\bAvalos\b"), "Ah-vah-los"), (re.compile(r"\bGL\.iNet\b"), "G L eye-net"), (re.compile(r"\bKVM\b"), "K V M"), (re.compile(r"\bOppenheim\b"), "Op-en-hime"), (re.compile(r"\bMohnot\b"), "Moh-note"), (re.compile(r"\bStrawbery Banke\b"), "Strawberry Bank"), (re.compile(r"\bGurman\b"), "Gur-man")]
PRONUNCIATIONS += [(re.compile(r"\bZhipu\b"), "Jee-poo"), (re.compile(r"\bLyndeborough\b"), "Lind-burr-oh"), (re.compile(r"\bKospi\b"), "Koss-pee"), (re.compile(r"\bLukoil\b"), "Loo-koil"), (re.compile(r"\bGLM-5\.4\b"), "G L M five point four"), (re.compile(r"\bAlexandr\b"), "Alexander"), (re.compile(r"\bAngara\b"), "Ahn-gah-rah"), (re.compile(r"\bWegmans\b"), "Weg-mans"), (re.compile(r"\bBoseman\b"), "Bose-man")]
PRONUNCIATIONS += [(re.compile(r"\bBayramov\b"), "Bye-rah-mov"), (re.compile(r"\bLaufey\b"), "Lau-fay"), (re.compile(r"\bKarabakh\b"), "Kara-bahk"), (re.compile(r"\bsheni\b"), "shay-nee"), (re.compile(r"\bLinstad\b"), "Lin-stad"), (re.compile(r"\bGlobeTopper\b"), "Globe Topper"), (re.compile(r"\bScreenConnect\b"), "Screen Connect")]
PRONUNCIATIONS += [(re.compile(r"\bUthmeier\b"), "Ooth-my-er"), (re.compile(r"\bParastoo\b"), "Pa-ras-too"), (re.compile(r"\bAhmadi\b"), "Ah-mah-dee"), (re.compile(r"\bQom\b"), "Gome"), (re.compile(r"\bvon der Leyen\b"), "fon dair Lie-en"), (re.compile(r"\bPhala\b"), "Fah-lah"), (re.compile(r"\bCantu\b"), "Can-too"), (re.compile(r"\bAkashi Kaikyo\b"), "Ah-kah-shee Kye-kyoh"), (re.compile(r"\bCanakkale\b"), "Cha-nahk-kah-leh"), (re.compile(r"\bSudeikis\b"), "Suh-day-kiss"), (re.compile(r"\bEva Yi Xie\b"), "Eva Yee Shyeh"), (re.compile(r"\bXie\b"), "Shyeh"), (re.compile(r"\bHeinemeier Hansson\b"), "Hy-neh-my-er Hahn-son"), (re.compile(r"\bpequalnp\b"), "P equals N P")]
PRONUNCIATIONS += [(re.compile(r"\bUlleung\b"), "Ool-lung"), (re.compile(r"\bZeeshan\b"), "Zee-shahn"), (re.compile(r"\bShenzhou\b"), "Shun-joe"), (re.compile(r"\bShirudo\b"), "Shee-roo-doe"), (re.compile(r"\bAWACS\b"), "A-wax"), (re.compile(r"\bHaymitch\b"), "Hay-mitch")]
PRONUNCIATIONS += [(re.compile(r"\bHasina\b"), "Hah-see-nah"), (re.compile(r"\bTarique\b"), "Tah-reek"), (re.compile(r"\bKEPCO\b"), "Kep-co"), (re.compile(r"\bNoiem\b"), "Noy-em"), (re.compile(r"\bDoucette\b"), "Doo-set"), (re.compile(r"\bEloy\b"), "Ee-loy"), (re.compile(r"\bPinal\b"), "Pee-nal"), (re.compile(r"\bCampillo\b"), "Cam-pee-yo"), (re.compile(r"\bBengaluru\b"), "Beng-guh-loo-roo"), (re.compile(r"\bWoburn\b"), "Woo-burn"), (re.compile(r"\bRothke\b"), "Roth-key"), (re.compile(r"\bNebius\b"), "Neb-ee-us"), (re.compile(r"\bEDITH\b"), "Edith")]
PRONUNCIATIONS += [(re.compile(r"\bAbu Nahl\b"), "Ah-boo Nahl"), (re.compile(r"\bNuro\b"), "Noo-roe"), (re.compile(r"\bVolant Manticore\b"), "Voh-lant Manticore"), (re.compile(r"\bJevons\b"), "Jev-unz")]
PRONUNCIATIONS += [(re.compile(r"\bHuawei\b"), "Wah-way"), (re.compile(r"\bMeng Wanzhou\b"), "Mung Wahn-joe"), (re.compile(r"\bOresund\b"), "Ur-eh-sund"), (re.compile(r"\bAnmer\b"), "An-mer"), (re.compile(r"\bShinyHunters\b"), "Shiny Hunters"), (re.compile(r"\bOkta\b"), "Ock-tah"), (re.compile(r"\bCigna\b"), "Sig-nah"), (re.compile(r"\bTallinn\b"), "Tah-lin"), (re.compile(r"\bShepperton\b"), "Shep-er-tun"), (re.compile(r"\bVNP\b"), "V N P")]
PRONUNCIATIONS += [(re.compile(r"\bSavasleyka\b"), "Sa-vas-lay-ka"), (re.compile(r"\bRosneft\b"), "Ross-neft"), (re.compile(r"\bHouthi\b"), "Hoo-thee"), (re.compile(r"\bAmran\b"), "Am-rahn"), (re.compile(r"\bMatuszak\b"), "Muh-too-zak"), (re.compile(r"\bBarreto\b"), "Bah-reh-toe"), (re.compile(r"\bKenzlee\b"), "Kenz-lee"), (re.compile(r"\bGallien's\b"), "Gal-ee-ens"), (re.compile(r"\bRaiden\b"), "Ray-den"), (re.compile(r"\bGameSir\b"), "Game Sir"), (re.compile(r"\bFail2Install\b"), "Fail to Install"), (re.compile(r"\bPascagoula\b"), "Pass-kuh-goo-luh")]
PRONUNCIATIONS += [(re.compile(r"\bAmbarella\b"), "Am-buh-rella"), (re.compile(r"\bNutanix\b"), "New-tanix"), (re.compile(r"\bBlysk\b"), "Blisk"), (re.compile(r"\bNaftogaz\b"), "Naf-toe-gaz"), (re.compile(r"\bDTEK\b"), "Dee-tek"), (re.compile(r"\bPoltava\b"), "Pol-tah-va"), (re.compile(r"\bAbuelouf\b"), "Ah-boo-eh-loof"), (re.compile(r"\bExito\b"), "Ek-see-toe"), (re.compile(r"\bBepiColombo\b"), "Beppy Colombo"), (re.compile(r"\bCoinkite\b"), "Coin-kite"), (re.compile(r"\bCOLDCARD\b"), "Cold Card"), (re.compile(r"\bCrookston\b"), "Crooks-ton"), (re.compile(r"\bpatio11\b"), "patio eleven"), (re.compile(r"\bGeran\b"), "Geh-rahn"), (re.compile(r"\bEmbraer\b"), "Em-bra-air"), (re.compile(r"\bStarmind\b"), "Star-mind"), (re.compile(r"\bSandisk\b"), "San-disk")]
PRONUNCIATIONS += [(re.compile(r"\bBraiins\b"), "Brains"), (re.compile(r"\bZodia\b"), "Zoh-dee-uh"), (re.compile(r"\bBotha\b"), "Boh-tuh"), (re.compile(r"\bGlein\b"), "Gline"), (re.compile(r"\bDirtyTesLa\b"), "Dirty Tesla"), (re.compile(r"\bStoxx\b"), "Stocks"), (re.compile(r"\bminibinders\b"), "mini-binders"), (re.compile(r"\bDAX\b"), "Dax")]
PRONUNCIATIONS += [(re.compile(r"\bKavukcuoglu\b"), "Kah-vook-choo-oh-loo"), (re.compile(r"\bTolyatti\b"), "Tol-yah-tee"), (re.compile(r"\bNizhnekamsk\b"), "Nizh-nyeh-kamsk"), (re.compile(r"\bRas Isa\b"), "Rahs Ee-sah"), (re.compile(r"\bKearney\b"), "Kar-nee"), (re.compile(r"\bHeinemeier\b"), "Hine-uh-my-er"), (re.compile(r"\bSawara\b"), "Sah-wah-rah"), (re.compile(r"\bPFAS\b"), "P-fass"), (re.compile(r"\bAmadey\b"), "Am-uh-day"), (re.compile(r"\bJardine\b"), "Jar-deen"), (re.compile(r"\bLiberman\b"), "Lee-ber-man"), (re.compile(r"\bLauzon\b"), "Law-zon")]
PRONUNCIATIONS += [(re.compile(r"\bWejherowo\b"), "Vey-heh-roh-voh"), (re.compile(r"\bRamayana\b"), "Rah-mah-yuh-nuh"), (re.compile(r"\bMalhotra\b"), "Mal-hoh-truh"), (re.compile(r"\bMalm\u00f6\b"), "Mal-mo"), (re.compile(r"\bBoneh\b"), "Boh-nay"), (re.compile(r"\bSanfilippo\b"), "San-fee-lee-po"), (re.compile(r"\bBinance\b"), "Bye-nance"), (re.compile(r"\bPicturesFoIder\b"), "Pictures Folder"), (re.compile(r"\bConcordia\b"), "Con-cor-dee-uh"), (re.compile(r"\bUnitree\b"), "Yoo-nee-tree"), (re.compile(r"\bBeHeard\b"), "Be Heard"), (re.compile(r"\bBeSeen\b"), "Be Seen"), (re.compile(r"\bTauman\b"), "Tow-man")]
PRONUNCIATIONS += [(re.compile(r"\bErd\u0151s\b"), "Air-dish"), (re.compile(r"\bGuillaume Baud\b"), "Ghee-yohm Bo"), (re.compile(r"\bBen-Gvir\b"), "Ben G-veer"), (re.compile(r"\bCordes\b"), "Cor-dez"), (re.compile(r"\bYnet\b"), "Why-net"), (re.compile(r"\bHaaretz\b"), "Ha-ah-rets"), (re.compile(r"\bLikud\b"), "Lee-kood"), (re.compile(r"\bYashar\b"), "Yah-shar"), (re.compile(r"\bKARTE\b"), "Kar-teh"), (re.compile(r"\bPLAID\b"), "Plaid"), (re.compile(r"\bApfelberg\b"), "Ap-fel-berg"), (re.compile(r"\bSumitomo\b"), "Soo-mee-toe-mo"), (re.compile(r"\bmedulloblastoma\b"), "med-yoo-lo-blas-toe-ma")]
PRONUNCIATIONS += [(re.compile(r"\bPuigdemont\b"), "Pooj-deh-mon"), (re.compile(r"\bRas Tanura\b"), "Rahs Tah-noo-rah"), (re.compile(r"\bCogentic\b"), "Co-jen-tic"), (re.compile(r"\bMediazona\b"), "Media-zona"), (re.compile(r"\bSchaefer\b"), "Shay-fer"), (re.compile(r"\bXREAL\b"), "X Real")]
PRONUNCIATIONS += [(re.compile(r"\bMattivi\b"), "Muh-tee-vee"), (re.compile(r"\bNajjaran\b"), "Nah-jah-rahn"), (re.compile(r"\bArmoon\b"), "Ar-moon"), (re.compile(r"\bBaharav-Miara\b"), "Ba-ha-rahv Mee-ah-rah"), (re.compile(r"\bElovitch\b"), "Eh-lo-vitch"), (re.compile(r"\bBezeq\b"), "Beh-zek"), (re.compile(r"\bShotwell\b"), "Shot-well"), (re.compile(r"\bSherrill\b"), "Sher-ill"), (re.compile(r"\bKanab\b"), "Kuh-nab"), (re.compile(r"\bAaronson\b"), "Air-un-sun"), (re.compile(r"\b1Password\b"), "One Password"), (re.compile(r"\bMcAfee\b"), "Mack-uh-fee")]
PRONUNCIATIONS += [(re.compile(r"\bAliyev\b"), "Ah-lee-yev"), (re.compile(r"\bMoolenaar\b"), "Moe-leh-nar"), (re.compile(r"\bDanijar Hafner\b"), "Dah-nee-yar Hahf-ner"), (re.compile(r"\bEmbo\b"), "Em-bo"), (re.compile(r"\bCerebras\b"), "Sare-uh-brass"), (re.compile(r"\bCellGemma\b"), "Cell Jemma"), (re.compile(r"\bJoomla\b"), "Joom-lah"), (re.compile(r"\bMaimonides\b"), "My-mon-ih-deez"), (re.compile(r"\bEdelberg\b"), "Ed-el-berg"), (re.compile(r"\bVeuger\b"), "Voy-ger"), (re.compile(r"\bBYachad\b"), "Bee-yah-khad")]
PRONUNCIATIONS += [(re.compile(r"\bMarinovka\b"), "Ma-ree-nov-ka"), (re.compile(r"\bBashkortostan\b"), "Bash-kor-toe-stahn"), (re.compile(r"\bTransneft\b"), "Trans-neft"), (re.compile(r"\bMeloni\b"), "Meh-low-nee"), (re.compile(r"\bRodenhuis\b"), "Roh-den-house"), (re.compile(r"\bCeppetelli\b"), "Chep-eh-tell-ee"), (re.compile(r"\bDidymos\b"), "Did-ih-moss"), (re.compile(r"\bDimorphos\b"), "Dye-mor-foss"), (re.compile(r"\bAliKhan\b"), "Ah-lee-kahn"), (re.compile(r"\bBangchak\b"), "Bahng-chahk"), (re.compile(r"\bJetten\b"), "Yet-en"), (re.compile(r"\bHochul\b"), "Ho-kull"), (re.compile(r"\bKueppers\b"), "Kew-pers"), (re.compile(r"\bVolgograd\b"), "Vol-go-grad"), (re.compile(r"\bVisegrad\b"), "Vish-eh-grahd")]
PRONUNCIATIONS += [(re.compile(r"\bSaccoccio\b"), "Sah-KOH-cho"), (re.compile(r"\bRheinmetall\b"), "Rine-metal"), (re.compile(r"\bDefrin\b"), "DEF-rin"), (re.compile(r"\bMingora\b"), "Min-GO-rah"), (re.compile(r"\bMehran\b"), "Meh-RAHN"), (re.compile(r"\bMohnot\b"), "MOH-not"), (re.compile(r"\bPulpo Mecanico\b"), "POOL-po Meh-KAH-nee-ko"), (re.compile(r"\bProcopio\b"), "Pro-KO-pee-oh"), (re.compile(r"\bKangmin\b"), "Kahng-min"), (re.compile(r"\bSkyguard\b"), "Sky-guard")]
PRONUNCIATIONS += [(re.compile(r"\bHernández de Cos\b"), "Er-NAN-dez deh Coss"), (re.compile(r"\bBoghossian\b"), "Bo-GOSS-ee-an"), (re.compile(r"\bSusitna\b"), "Soo-SIT-nuh"), (re.compile(r"\bKeim\b"), "Kime"), (re.compile(r"\bKubernetes\b"), "Koo-ber-NET-eez"), (re.compile(r"\bGyumri\b"), "GYOOM-ree"), (re.compile(r"\bEni\b"), "Eh-nee"), (re.compile(r"\bGad Saad\b"), "Gad Sahd")]
PRONUNCIATIONS += [(re.compile(r"\bJazan\b"), "Jah-zahn"), (re.compile(r"\bCacti\b"), "Cack-tie"), (re.compile(r"\bAhnLab\b"), "Ahn Lab"), (re.compile(r"\bDesktopOK\b"), "Desktop O K"), (re.compile(r"\bQ-Dir\b"), "Cue-Deer"), (re.compile(r"\bGaddy\b"), "Gad-ee"), (re.compile(r"\bVanderveer\b"), "Van-der-veer"), (re.compile(r"\bXTB\b"), "X T B"), (re.compile(r"JCP&L"), "J C P and L"), (re.compile(r"PSE&G"), "P S E and G"), (re.compile(r"\bSandyofCthulhu\b"), "Sandy of Kuh-thoo-loo"), (re.compile(r"\bAramco\b"), "Ah-ram-co"), (re.compile(r"\bAndrés\b"), "An-dress")]
PRONUNCIATIONS += [(re.compile(r"\bShahram Irani\b"), "Shah-rahm Ee-rah-nee"), (re.compile(r"\bHengam\b"), "Hen-gahm"), (re.compile(r"\bGoltermann\b"), "Gol-ter-man"), (re.compile(r"\breposurgeon\b"), "repo surgeon"), (re.compile(r"\bWeihnachtsmarkt\b"), "Vy-nahkts-markt"), (re.compile(r"\bAbma's\b"), "Ab-muh's"), (re.compile(r"\bRakia\b"), "Rah-kee-uh"), (re.compile(r"\beSentire\b"), "ee-Sen-tire"), (re.compile(r"\bVinci RAT\b"), "Vin-chee rat"), (re.compile(r"\bLeidos\b"), "Lie-dose")]
PRONUNCIATIONS += [(re.compile(r"\bFrech\b"), "Fresh"), (re.compile(r"\bSchirano\b"), "Skih-rah-no"), (re.compile(r"\bHoopla\b"), "Hoop-lah")]
PRONUNCIATIONS += [(re.compile(r"\bTajani\b"), "Tah-yah-nee"), (re.compile(r"\bLescure\b"), "Less-cure"), (re.compile(r"\bINSEE\b"), "In-say"), (re.compile(r"\bJulissa\b"), "Hoo-lee-sah"), (re.compile(r"\bWhiteArmor\b"), "White Armor"), (re.compile(r"\bCoulee\b"), "Koo-lee")]
PRONUNCIATIONS += [(re.compile(r"\bAschenbrenner\b"), "Ash-en-brenner"), (re.compile(r"\bNizhyn\b"), "Nee-zhin"), (re.compile(r"\bSybiha\b"), "Sih-bee-ha"), (re.compile(r"\bSobyanin\b"), "So-byah-nin"), (re.compile(r"\bChiang Wan-an\b"), "Jyahng Wahn-ahn"), (re.compile(r"\bChen Ting-fei\b"), "Chen Ting-fay"), (re.compile(r"\bChanghua\b"), "Chahng-hwah"), (re.compile(r"\bPenghu\b"), "Pung-hoo"), (re.compile(r"\bKeelung\b"), "Kee-lung"), (re.compile(r"\bTaichung\b"), "Tie-chung"), (re.compile(r"\bTainan\b"), "Tie-nahn"), (re.compile(r"\bAsadabad\b"), "Ah-sah-dah-bahd"), (re.compile(r"\bKunar\b"), "Koo-nar"), (re.compile(r"\bNFS2ROOT\b"), "N F S to root"), (re.compile(r"\bpCloud\b"), "P Cloud"), (re.compile(r"\bPDSA\b"), "P D S A"), (re.compile(r"\bPicturesFoIder\b"), "Pictures Folder"), (re.compile(r"\bNicolls\b"), "Nickels"), (re.compile(r"\bStraubel\b"), "Straw-bel"), (re.compile(r"\bArbus\b"), "Ar-bus"), (re.compile(r"\bWhatmore\b"), "Wot-more"), (re.compile(r"\bBryansk\b"), "Bree-ansk")]
PRONUNCIATIONS += [(re.compile(r"\bLee Shu-chuan\b"), "Lee Shoo-chwan"), (re.compile(r"\bSu Chiao-hui\b"), "Soo Chyow-hway"), (re.compile(r"\bHo Hsin-chun\b"), "Huh Shin-chun"), (re.compile(r"\bJohnny Chiang\b"), "Johnny Jyahng"), (re.compile(r"\bLu Shiow-yen\b"), "Loo Shyoh-yen"), (re.compile(r"\bKaohsiung\b"), "Gow-shyoong"), (re.compile(r"\bTaoyuan\b"), "Tao-yu-en"), (re.compile(r"\bEMAG\b"), "Ee-mahg"), (re.compile(r"\bDurov\b"), "Doo-rov"), (re.compile(r"\bPohnpei\b"), "Pone-pay"), (re.compile(r"\bDaigle\b"), "Day-gull"), (re.compile(r"\bBulleit\b"), "Bull-it"), (re.compile(r"\beCitizen\b"), "e-Citizen"), (re.compile(r"\bNocta\b"), "Nock-tuh"), (re.compile(r"\bMohnot\b"), "Moh-note"), (re.compile(r"\bHockley\b"), "Hock-lee")]
PRONUNCIATIONS += [(re.compile(r"\bFeij\u00f3o\b"), "Fay-ho-oh"), (re.compile(r"\bGavdos\b"), "Gahv-thos"), (re.compile(r"\bUNIFIL\b"), "Yoo-nee-fil"), (re.compile(r"\bNawaf Salam\b"), "Nah-wahf Sah-lahm"), (re.compile(r"\bCeuta\b"), "Say-oo-tah"), (re.compile(r"\bmikepat\b"), "mike pat")]
PRONUNCIATIONS += [(re.compile(r"\bLiliuokalani\b"), "Lee-lee-oo-oh-kah-lah-nee"), (re.compile(r"\bHilo\b"), "Hee-lo"), (re.compile(r"\bpoteto\b"), "po-tay-toe"), (re.compile(r"\bTodoist\b"), "To-doo-ist"), (re.compile(r"\bSalihefendic\b"), "Sah-lee-heh-fen-ditch"), (re.compile(r"\bGault\b"), "Gawlt"), (re.compile(r"\bMoe Bye\b"), "Mo Bay"), (re.compile(r"\bTansu Yegen\b"), "Tahn-soo Yeh-gen")]

PRONUNCIATIONS += [(re.compile(r"\bKristersson\b"), "Kris-ter-shon"), (re.compile(r"\bDadgostar\b"), "Dad-go-star"), (re.compile(r"\bNooshi\b"), "Noo-shee"), (re.compile(r"\bMysterio\b"), "Miss-teh-ree-oh"), (re.compile(r"\bPeltan\b"), "Pel-tan"), (re.compile(r"\bTomie dePaola\b"), "Tommy deh-pow-la"), (re.compile(r"\bARCHER2\b"), "Archer 2"), (re.compile(r"\bIsambard\b"), "Iz-am-bard"), (re.compile(r"\bHAWK\b"), "Hawk"), (re.compile(r"\bmikepat711\b"), "mike pat seven eleven"), (re.compile(r"\bFluman\b"), "Floo-man"), (re.compile(r"\bRathburn\b"), "Rath-burn"), (re.compile(r"\bpuggle\b"), "pug-ul"), (re.compile(r"\bN\u00fa\u00f1ez\b"), "Noon-yez"), (re.compile(r"\bCharacter\.AI\b"), "Character A I")]
PRONUNCIATIONS += [(re.compile(r"\bBuldir\b"), "Bool-deer"), (re.compile(r"\bAbascal\b"), "Ah-bahs-kahl"), (re.compile(r"\bN\u00fa\u00f1ez\b"), "Noon-yeth"), (re.compile(r"\bLaennec\b"), "Lay-neck"), (re.compile(r"\bRhamondre\b"), "Ruh-mon-dray"), (re.compile(r"\bKalai\b"), "Kah-lie"), (re.compile(r"\bJagex\b"), "Jay-gex"), (re.compile(r"\bLe Moyne\b"), "Luh Moyn"), (re.compile(r"\bAur\u00e9lie\b"), "Oh-ray-lee"), (re.compile(r"\bPichai\b"), "Pih-chai"), (re.compile(r"\bDuterte\b"), "Doo-tair-teh"), (re.compile(r"\beasyDNS\b"), "easy D N S"), (re.compile(r"\beasyMail\b"), "easy Mail")]
PRONUNCIATIONS += [(re.compile(r"\bKobeissi\b"), "Ko-bay-see"), (re.compile(r"\bSarkozy\b"), "Sar-ko-zee"), (re.compile(r"\bGaddafi\b"), "Ga-dah-fee"), (re.compile(r"\bTarga\b"), "Tar-guh"), (re.compile(r"\bCrowther\b"), "Crow-thur"), (re.compile(r"\bLetsis\b"), "Let-sis"), (re.compile(r"\bPyrenees\b"), "Peer-uh-neez"), (re.compile(r"\bre:Invent\b"), "re-Invent"), (re.compile(r"\bReact2Keys\b"), "React to Keys"), (re.compile(r"\bReact2Shell\b"), "React to Shell")]
PRONUNCIATIONS += [(re.compile(r"\bVedomosti\b"), "Veh-duh-most-ee"), (re.compile(r"\bAuberon\b"), "Oh-ber-on"), (re.compile(r"\bSemafor\b"), "Sem-uh-for"), (re.compile(r"\bBeriont\b"), "Bear-ee-ont"), (re.compile(r"\bKeurig\b"), "Kyoor-ig")]
PRONUNCIATIONS += [(re.compile(r"\bMladenov\b"), "Mlah-deh-noff"), (re.compile(r"\bJeftovic\b"), "Jef-toe-vitch"), (re.compile(r"\bML-KEM\b"), "M L Kem"), (re.compile(r"\bTrojanPony\b"), "Trojan Pony"), (re.compile(r"\bLurcher\b"), "Ler-cher"), (re.compile(r"\beasyMail\b"), "easy Mail"), (re.compile(r"\bCygnus\b"), "Sig-nus")]
PRONUNCIATIONS += [(re.compile(r"\bGroktimus\b"), "Grok-tie-mus"), (re.compile(r"\bTurturro\b"), "Tur-toor-oh"), (re.compile(r"\bJeon Do-yeon\b"), "Jun Doe-yun"), (re.compile(r"\bLibsyn\b"), "Lib-sin"), (re.compile(r"\bAcast\b"), "A-cast"), (re.compile(r"\bRyer\b"), "Rye-er"), (re.compile(r"\bMolesworth\b"), "Moles-worth"), (re.compile(r"\bKhanna\b"), "Kah-nuh")]
PRONUNCIATIONS += [(re.compile(r"\bTZRat\b"), "T Z Rat"), (re.compile(r"\bESET\b"), "Ee-set"), (re.compile(r"\bCyberStrikeAI\b"), "Cyber Strike A I"), (re.compile(r"\bDeepInfer\b"), "Deep Infer"), (re.compile(r"\bBenesch\b"), "Ben-esh"), (re.compile(r"\bPennichuck\b"), "Penny-chuck"), (re.compile(r"\bBanderol\b"), "Ban-deh-roll")]
PRONUNCIATIONS += [(re.compile(r"\bDjango4Shell\b"), "Jango for Shell"), (re.compile(r"\bGeoDjango\b"), "Geo Jango"), (re.compile(r"\bDjango\b"), "Jango"), (re.compile(r"\bpepernoten\b"), "pay-per-no-ten"), (re.compile(r"\bCambricon\b"), "Cam-bri-con"), (re.compile(r"\bLangone\b"), "Lan-gone"), (re.compile(r"\bT-Head\b"), "T Head"), (re.compile(r"\bMurkowski\b"), "Mur-cow-skee")]
PRONUNCIATIONS += [(re.compile(r"\bBarnegat\b"), "Bar-nuh-gat"), (re.compile(r"\bPrelogar\b"), "Prel-uh-gar"), (re.compile(r"\bDirtyTesLa\b"), "Dirty Tesla"), (re.compile(r"\bMounjaro\b"), "Mown-jar-oh"), (re.compile(r"\bZepbound\b"), "Zep-bound")]
PRONUNCIATIONS += [(re.compile(r"\bChaffee\b"), "Chay-fee"), (re.compile(r"\bH\u00fcller\b"), "Hew-ler"), (re.compile(r"\bMohnot\b"), "Moh-not"), (re.compile(r"\bMoynihan\b"), "Moy-nuh-han"), (re.compile(r"\bLutnick\b"), "Lut-nick"), (re.compile(r"\bMegaspeed\b"), "Mega-speed"), (re.compile(r"\bPatchstack\b"), "Patch-stack")]
PRONUNCIATIONS += [(re.compile(r"\bNidal Hasan\b"), "Nee-dahl Hah-sahn"), (re.compile(r"\bHasan's\b"), "Hah-sahn's"), (re.compile(r"\bHasan\b"), "Hah-sahn"), (re.compile(r"\bPagano\b"), "Pah-gah-no"), (re.compile(r"\bCohen-Lenstra\b"), "Coe-en Len-struh"), (re.compile(r"\bDerhak\b"), "Der-hack"), (re.compile(r"\bIonQ\b"), "Eye-on Q"), (re.compile(r"\bFive-0\b"), "Five-O"), (re.compile(r"\bKimley-Horn\b"), "Kim-lee Horn"), (re.compile(r"\bFoxconn\b"), "Fox-con")]
PRONUNCIATIONS += [(re.compile(r"\bTianwen\b"), "Tyen-wen"), (re.compile(r"\bKamo'oalewa\b"), "Kah-mo-oh-ah-lay-vah"), (re.compile(r"\bPoincar[eé]\b"), "Pwan-car-ay"), (re.compile(r"\bSaronic\b"), "Suh-ron-ick"), (re.compile(r"\bKaniv\b"), "Kah-neev"), (re.compile(r"\bOpenEMR\b"), "Open E M R"), (re.compile(r"\bVulnCheck\b"), "Vuln Check"), (re.compile(r"\bAlpha DaRT\b"), "Alpha Dart"), (re.compile(r"\bTeortaxes\b"), "Tay-or-tax-eez"), (re.compile(r"\bmyQ\b"), "my Q")]
# S&P: edge-tts pauses after S ("S, and P"). Essenpee is the quick ess-en-pee Americans say.
PRONUNCIATIONS += [
    (re.compile(r"\bS\s*(?:&(?:amp;)?)\s*P(['’]s)?(?=500\b)", re.I), r"Essenpee\1 "),
    (re.compile(r"\bS\s*(?:&(?:amp;)?)\s*P(['’]s)?\b", re.I), r"Essenpee\1"),
]
PRONUNCIATIONS += [(re.compile(r"\bWeslaco\b"), "Wes-lah-ko"), (re.compile(r"\bTucci\b"), "Too-chee"), (re.compile(r"\bMobLand\b"), "Mob Land"), (re.compile(r"\bReLeak\b"), "Re-leak"), (re.compile(r"\bFrontierCS\b"), "Frontier C S"), (re.compile(r"\bEl Ni[ñn]o\b"), "El Neen-yo"), (re.compile(r"\bAl Khair\b"), "Al Kair"), (re.compile(r"\bpoliticalmath\b"), "political math")]
PRONUNCIATIONS += [(re.compile(r"\bTeter\b"), "Tee-ter"), (re.compile(r"\bNetskope\b"), "Net-scope"), (re.compile(r"\bDenholm\b"), "Den-holm"), (re.compile(r"\bSauer\b"), "Sour"), (re.compile(r"\bRafah\b"), "Rah-fah"), (re.compile(r"\bKamen\b"), "Kay-men"), (re.compile(r"\b25YearsAgoLive\b"), "Twenty Five Years Ago Live"), (re.compile(r"\bChatGPTforce\b"), "Chat G P T force"), (re.compile(r"\bStraubel\b"), "Straw-bel")]
PRONUNCIATIONS += [(re.compile(r"\bFournier\b"), "Forn-yay"), (re.compile(r"\bTaranaki\b"), "Tah-rah-nah-kee"), (re.compile(r"\bfarzyness\b"), "farzy-ness"), (re.compile(r"\bIPv6\b"), "I P v six"), (re.compile(r"\bBALL x PIT\b"), "Ball ex Pit"), (re.compile(r"\bSchimmel\b"), "Shim-ul"), (re.compile(r"\bPillowfort\b"), "Pillow-fort"), (re.compile(r"\bPflugerville\b"), "Floo-ger-ville")]
PRONUNCIATIONS += [(re.compile(r"\bSarov\b"), "Sah-rov"), (re.compile(r"\bNizhny Novgorod\b"), "Nizh-nee Nov-guh-rod"), (re.compile(r"\bChutkan\b"), "Chut-kan"), (re.compile(r"\bIREN\b"), "Eye-ren"), (re.compile(r"\bAdvantest\b"), "Ad-van-test"), (re.compile(r"\bKommersant\b"), "Ko-mer-sant"), (re.compile(r"\bFerome\b"), "Fer-ohm"), (re.compile(r"\bantirez\b"), "anti-rez"), (re.compile(r"\bPennichuck\b"), "Penny-chuck")]
PRONUNCIATIONS += [(re.compile(r"\bPanthalassa\b"), "Pan-thuh-lass-uh"), (re.compile(r"\bNasenyi\b"), "Nah-sen-yee"), (re.compile(r"\bChuang\b"), "Chwong"), (re.compile(r"\bMedGemma\b"), "Med Gemma"), (re.compile(r"\bCHORUS\b"), "Chorus"), (re.compile(r"\b10-Q\b"), "ten Q")]
PRONUNCIATIONS += [(re.compile(r"\bFujairah\b"), "Foo-jy-rah"), (re.compile(r"\bLavrov\b"), "Lah-vrov"), (re.compile(r"\bYoon Suk Yeol\b"), "Yoon Sook-yuhl"), (re.compile(r"\bAcronis\b"), "Ack-ro-nis"), (re.compile(r"\bcPanel\b"), "C Panel"), (re.compile(r"\bDeepSWE\b"), "Deep S W E")]
PRONUNCIATIONS += [(re.compile(r"\bBukele\b"), "Boo-KEH-leh"), (re.compile(r"\bLagarde\b"), "La-GARD"), (re.compile(r"\bCarrefour\b"), "Car-FOOR"), (re.compile(r"\bNabih Berri\b"), "NAH-bee BEH-ree"), (re.compile(r"\bDumfries\b"), "Dum-FREESS"), (re.compile(r"\bCaples\b"), "KAY-pulls"), (re.compile(r"\bConroe\b"), "CON-roe"), (re.compile(r"\bMagarian\b"), "Muh-GAIR-ee-un"), (re.compile(r"\bCerebras\b"), "SAIR-uh-brass")]
PRONUNCIATIONS += [(re.compile(r"\bMetreweli\b"), "Met-ruh-WELL-ee"), (re.compile(r"\bMangione\b"), "Man-JOE-nee"), (re.compile(r"\bShikama\b"), "Shee-KAH-mah"), (re.compile(r"\bMahito\b"), "Mah-HEE-toe"), (re.compile(r"\bMibe\b"), "MEE-beh"), (re.compile(r"\bNingde\b"), "Ning-duh"), (re.compile(r"\bJikeng\b"), "Jee-kung"), (re.compile(r"\bO'Rear\b"), "Oh-REER"), (re.compile(r"\blenacapavir\b"), "len-uh-KAP-uh-veer"), (re.compile(r"\bVeeam\b"), "VEE-um"), (re.compile(r"\bHetero\b"), "HET-er-oh"), (re.compile(r"\bHyla\b"), "HY-luh")]
PRONUNCIATIONS += [(re.compile(r"\bReko Diq\b"), "Ray-ko Deek"), (re.compile(r"\bBalochistan\b"), "Ba-loh-chi-stahn"), (re.compile(r"\bBaloch\b"), "Ba-lohch"), (re.compile(r"\bZamir\b"), "Zah-meer"), (re.compile(r"\bHickam\b"), "Hick-um")]
PRONUNCIATIONS += [(re.compile(r"\bDrapatyi\b"), "Drah-pah-tee"), (re.compile(r"\bMykhailo\b"), "Mee-khai-lo"), (re.compile(r"\bAnnamacharya\b"), "Ah-nuh-muh-char-yuh"), (re.compile(r"\bBrahmam Okkate\b"), "Brah-mum Oh-kuh-tay"), (re.compile(r"\bTaiex\b"), "Tie-ex"), (re.compile(r"\bModexus\b"), "Mo-dex-us"), (re.compile(r"\bBegay\b"), "Buh-gay"), (re.compile(r"\bGendron\b"), "Jen-dron"), (re.compile(r"\bVestas\b"), "Vest-us"), (re.compile(r"\bTelugu\b"), "Tel-oo-goo"), (re.compile(r"\bVineel Garisa Mahal\b"), "Vih-neel Guh-ree-suh Muh-hahl"), (re.compile(r"\bRivian\b"), "Riv-ee-un")]
PRONUNCIATIONS += [(re.compile(r"\bLiang\b"), "Lee-ahng"), (re.compile(r"\bFarasan\b"), "Fah-rah-sahn"), (re.compile(r"\bTouray\b"), "Too-rye"), (re.compile(r"\bThan Nhon\b"), "Tahn Nyon"), (re.compile(r"\bNguyen Dinh Dinh\b"), "Win Din Din"), (re.compile(r"\bDinh\b"), "Din"), (re.compile(r"\bDa Nang\b"), "Dah Nahng"), (re.compile(r"\bMarlyne\b"), "Mar-leen"), (re.compile(r"\bNROL-132\b"), "N R O L one thirty-two"), (re.compile(r"\bDeKalb\b"), "Dee-Kab"), (re.compile(r"\bCR2032\b"), "C R twenty thirty-two"), (re.compile(r"\bZimbra\b"), "Zim-bruh")]
PRONUNCIATIONS += [(re.compile(r"\bPaparo\b"), "Pah-PAR-oh"), (re.compile(r"\bNaqvi\b"), "Nuck-vee"), (re.compile(r"\bMutfwang\b"), "Moot-fwahng"), (re.compile(r"\bBarkin Ladi\b"), "Bar-kin Lah-dee"), (re.compile(r"\bBerom\b"), "Beh-rom"), (re.compile(r"\bEuless\b"), "You-liss"), (re.compile(r"\bShiyan\b"), "Shee-yen"), (re.compile(r"\bMeink\b"), "Mink"), (re.compile(r"\bBN254\b"), "B N two fifty-four")]
PRONUNCIATIONS += [(re.compile(r"\bFaisaliah\b"), "Fy-sal-ee-uh"), (re.compile(r"\bSiloam\b"), "Sigh-lome"), (re.compile(r"\bYunyi\b"), "Yoon-yee"), (re.compile(r"\bNgai\b"), "Nye"), (re.compile(r"\bFatu Hiva\b"), "Fah-too Hee-vah"), (re.compile(r"\bMarquesas\b"), "Mar-kay-suss"), (re.compile(r"\bKearsarge\b"), "Keer-sarj"), (re.compile(r"\bMonash\b"), "Moh-nash"), (re.compile(r"\bHarned\b"), "Har-ned")]
PRONUNCIATIONS += [(re.compile(r"\bKoretskyi\b"), "Ko-rets-kee"), (re.compile(r"\bSerhii\b"), "Sair-hee"), (re.compile(r"\bGwangju\b"), "Gwahng-joo"), (re.compile(r"\bMaloy\b"), "Muh-loy")]
PRONUNCIATIONS += [(re.compile(r"\bCygames\b"), "Sy-games"), (re.compile(r"\bTechorus\b"), "Teh-kor-us"), (re.compile(r"\bMusume\b"), "Moo-soo-meh"), (re.compile(r"\bEutelsat\b"), "You-tel-sat"), (re.compile(r"\bGranblue\b"), "Gran-blue")]
PRONUNCIATIONS += [(re.compile(r"\bBollore\b"), "Bol-or-ay"), (re.compile(r"\bZhuhai\b"), "Joo-high"), (re.compile(r"\bCOMAC\b"), "Co-mack"), (re.compile(r"\bClase\b"), "Clah-say"), (re.compile(r"\bLome\b"), "Lo-may"), (re.compile(r"\bEmperador\b"), "Em-peh-rah-dor"), (re.compile(r"\bNestle\b"), "Ness-lay"), (re.compile(r"\bChalamet\b"), "Shal-a-may"), (re.compile(r"\bTimothee\b"), "Tim-oh-tay"), (re.compile(r"\bGrand Rex\b"), "Grahn Rex"), (re.compile(r"\bADS-B\b"), "A D S B"), (re.compile(r"\bPaterna\b"), "Pa-ter-na"), (re.compile(r"\bKrinsky\b"), "Krin-skee"), (re.compile(r"\bMonero\b"), "Mo-nair-oh")]
PRONUNCIATIONS += [(re.compile(r"\bHaerin\b"), "Hay-rin"), (re.compile(r"\bHyein\b"), "Hyeh-in"), (re.compile(r"\bMinji\b"), "Min-jee"), (re.compile(r"\bHanni\b"), "Hah-nee"), (re.compile(r"\bnyala\b"), "nee-ah-lah"), (re.compile(r"\bAikido\b"), "Eye-kee-doh"), (re.compile(r"\blevelsio\b"), "levels I O"), (re.compile(r"\bNimroz\b"), "Nim-roz")]
PRONUNCIATIONS += [(re.compile(r"\bSiegmund\b"), "Zeeg-moont"), (re.compile(r"\bSaxony-Anhalt\b"), "Saxony Ahn-hahlt"), (re.compile(r"\bAfD\b"), "A F D"), (re.compile(r"\bCenat\b"), "Seh-nat"), (re.compile(r"\bPolymeropoulos\b"), "Polly-mer-op-oh-luss"), (re.compile(r"\bBhattacharya\b"), "Bah-tah-char-ya"), (re.compile(r"\bMallee\b"), "Mal-ee"), (re.compile(r"\bFortra\b"), "For-trah")]
PRONUNCIATIONS += [(re.compile(r"\bNemesIIS\b"), "Nemesis"), (re.compile(r"\bNavan\b"), "Nav-un"), (re.compile(r"\bDeLauro\b"), "Duh-lor-oh")]
PRONUNCIATIONS += [(re.compile(r"\bIvanti\b"), "Eye-van-tee"), (re.compile(r"\bSutphin\b"), "Sut-fin"), (re.compile(r"\bVevo\b"), "Vee-vo"), (re.compile(r"\bTurntag\b"), "Turn-tag"), (re.compile(r"\bAeroVironment\b"), "Aero-Vironment")]
PRONUNCIATIONS += [(re.compile(r"\bNavojoa\b"), "Nah-vo-ho-ah"), (re.compile(r"\bMacklem\b"), "Mack-lum"), (re.compile(r"\bJabalya\b"), "Jah-bahl-yah"), (re.compile(r"\bRoemmele\b"), "Rom-uh-lee")]
PRONUNCIATIONS += [(re.compile(r"\bNscale\b"), "N-scale"), (re.compile(r"\bGottheimer\b"), "Got-high-mer"), (re.compile(r"\bThune\b"), "Thoon"), (re.compile(r"\bJarquavis\b"), "Jar-kway-vis")]
PRONUNCIATIONS += [(re.compile(r"\bEamonn\b"), "Ay-mun"), (re.compile(r"\bHaverhill\b"), "Hay-vrill"), (re.compile(r"\bSeebeck\b"), "Zay-beck"), (re.compile(r"\bMandiant\b"), "Man-dee-ant"), (re.compile(r"\bKaani\b"), "Kah-nee"), (re.compile(r"\bChangi\b"), "Chahng-ee"), (re.compile(r"\bLPDDR6\b"), "L-P-D-D-R six")]
PRONUNCIATIONS += [(re.compile(r"Chernihiv"), "Cher-NEE-hiv"), (re.compile(r"Kherson"), "Kher-SAWN"), (re.compile(r"Vite"), "Veet"), (re.compile(r"Pocatello"), "Poe-kuh-TELL-oh"), (re.compile(r"Sophos"), "SO-foss"), (re.compile(r"Sirchenko"), "Seer-CHEN-ko"), (re.compile(r"Ushakov"), "oo-SHAH-kov"), (re.compile(r"Oryol"), "Or-YOLE"), (re.compile(r"Shanxi"), "Shahn-SHEE")]
PRONUNCIATIONS += [(re.compile(r"Semikin"), "Seh-mee-kin"), (re.compile(r"Caterham"), "Kay-ter-um"), (re.compile(r"Wickline"), "Wick-line")]
PRONUNCIATIONS += [(re.compile(r"\bMusial\b"), "Mew-zee-ul"), (re.compile(r"\bSchanuel's\b"), "Shah-noo-el's"), (re.compile(r"\bDedekind\b"), "Day-duh-kind"), (re.compile(r"\bMercor\b"), "Mer-core"), (re.compile(r"\bMacut\b"), "Mah-tsoot"), (re.compile(r"\bBaric\b"), "Bah-reech"), (re.compile(r"\bmemeticsisyphus\b"), "memetic Sisyphus"), (re.compile(r"\bPirrip\b"), "Pir-rip")]
PRONUNCIATIONS += [(re.compile(r"\bVooruit\b"), "Voh-rowt"), (re.compile(r"\bDAZN\b"), "Da Zone"), (re.compile(r"\bUlanqab\b"), "Oo-lahn-chahb"), (re.compile(r"\bDePue\b"), "Deh-pew"), (re.compile(r"\b1\.1\.1\.1\b"), "one dot one dot one dot one")]
PRONUNCIATIONS += [(re.compile(r"\bGansu\b"), "Gahn-soo"), (re.compile(r"\bNingxia\b"), "Ning-shyah"), (re.compile(r"\bIIS2Bleed\b"), "I I S 2 Bleed"), (re.compile(r"\bRaa Atoll\b"), "Rah Atoll")]
PRONUNCIATIONS += [(re.compile(r"\brhensing\b"), "R Hensing"), (re.compile(r"\bGaucho's Way\b"), "Gow-cho's Way")]
PRONUNCIATIONS += [(re.compile(r"\bTo Lam\b"), "Toe Lum"), (re.compile(r"\bKakaoTalk\b"), "Kah-kow Talk"), (re.compile(r"\bKakao\b"), "Kah-kow"), (re.compile(r"\bGuardio\b"), "Gar-dee-oh"), (re.compile(r"\bDMARC\b"), "D-mark"), (re.compile(r"\bDKIM\b"), "D-kim"), (re.compile(r"\bFISA\b"), "Fy-suh"), (re.compile(r"\bMassaponax\b"), "Mass-uh-pon-ax"), (re.compile(r"\bNegan\b"), "Nee-gun"), (re.compile(r"\bEQS\b"), "E Q S"), (re.compile(r"\bLee Jae Myung\b"), "Lee Jay Myung")]
PRONUNCIATIONS += [(re.compile(r"\bChinakuri\b"), "Chin-uh-koo-ree"), (re.compile(r"\bAsansol\b"), "Uh-sun-soal"), (re.compile(r"\bAkira\b"), "Uh-keer-uh"), (re.compile(r"\bYotpo\b"), "Yot-po"), (re.compile(r"\bHEICO\b"), "High-co"), (re.compile(r"\bLumbee\b"), "Lum-bee"), (re.compile(r"\bRobeson\b"), "Robe-sun"), (re.compile(r"\bStellantis\b"), "Stel-lahn-tis")]
PRONUNCIATIONS += [(re.compile(r"\bRaoni\b"), "Hah-oh-nee"), (re.compile(r"\bMetuktire\b"), "Meh-took-tee-reh"), (re.compile(r"\bKayapo\b"), "Kai-ah-poh"), (re.compile(r"\bTemerario\b"), "Teh-meh-rah-ree-oh"), (re.compile(r"\bAthene\b"), "Uh-thee-nee"), (re.compile(r"\bVought\b"), "Vote")]
PRONUNCIATIONS += [(re.compile(r"\bPeterburs\b"), "Pee-ter-burz"), (re.compile(r"\bKallas\b"), "Kah-lahs"), (re.compile(r"\bHomel\b"), "Ho-mel"), (re.compile(r"\bMcDougald\b"), "Mick-Doo-guld")]
PRONUNCIATIONS += [(re.compile(r"\bDEUTZ\b"), "Doyts"), (re.compile(r"\bSerDia\b"), "Ser-dee-ah"), (re.compile(r"\bLomibao\b"), "Lo-mee-bow"), (re.compile(r"\bStachura\b"), "Stuh-hoo-ruh"), (re.compile(r"\bOchoa\b"), "Oh-cho-ah"), (re.compile(r"\bPeltan\b"), "Pel-tun")]
PRONUNCIATIONS += [(re.compile(r"\bJongju\b"), "Jung-joo"), (re.compile(r"\bLyria\b"), "Leer-ee-uh"), (re.compile(r"\bOnapsis\b"), "Oh-nap-sis"), (re.compile(r"\bHuochai\b"), "Hwaw-chai"), (re.compile(r"\bJabil\b"), "Jay-bill"), (re.compile(r"\bBurchett\b"), "Bur-chet"), (re.compile(r"\bKN-23\b"), "K N twenty-three"), (re.compile(r"\bCoale\b"), "Cole"), (re.compile(r"\bSynthID\b"), "Synth I D"), (re.compile(r"\bGomel\b"), "Go-mel")]
PRONUNCIATIONS += [(re.compile(r"\bSaicic\b"), "Sigh-chitch"), (re.compile(r"\bDacic\b"), "Dah-chitch"), (re.compile(r"\bKaric\b"), "Kah-ritch"), (re.compile(r"\bBaric\b"), "Bah-ritch"), (re.compile(r"\bEsmeraldas\b"), "Es-meh-rahl-dahs"), (re.compile(r"\bElluswamy\b"), "El-loo-swah-mee"), (re.compile(r"\bHaight\b"), "Hate"), (re.compile(r"\bDohet\b"), "Doh-het"), (re.compile(r"\bBhutan\b"), "Boo-tahn"), (re.compile(r"\bSharaf\b"), "Shah-raf")]
PRONUNCIATIONS += [(re.compile(r"\bSoberon\b"), "So-beh-rohn"), (re.compile(r"\bLeverkusen\b"), "Lay-ver-koo-zen"), (re.compile(r"\bHensoldt\b"), "Hen-zolt"), (re.compile(r"\bPrecivityAD2\b"), "Pre-siv-ity A D two"), (re.compile(r"\bAdalFlow\b"), "Addle-flow"), (re.compile(r"\bHaloPSA\b"), "Halo P S A"), (re.compile(r"\bHalo2Shell\b"), "Halo to Shell"), (re.compile(r"\btastytrade\b"), "tasty trade"), (re.compile(r"\bSaylyugemsky\b"), "Sigh-lyoo-gem-skee"), (re.compile(r"\bWebMCP\b"), "Web M C P"), (re.compile(r"\bsemrush\b", re.I), "Semrush"), (re.compile(r"\bTrail_Cams\b"), "Trail Cams"), (re.compile(r"\bCthulhu\b"), "Kuh-thoo-loo"), (re.compile(r"\bGuzman\b"), "Goos-mahn")]
# Lowercase stress caps (e.g. HEG-seth -> heg-seth) after ALL additions above, so later lists are covered too.
PRONUNCIATIONS = [(p, re.sub(r"[A-Z]{2,}", lambda m: m.group(0).lower(), r)) for p, r in PRONUNCIATIONS]
# US states and DC, for City, ST expansion in spoken text.
_STATE_ABBR = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "DC",
}
_STATE_NAMES = sorted(set(list(_STATE_ABBR.values()) + ["District of Columbia", "D.C."]), key=len, reverse=True)
_STATE_NAME_RE = "|".join(re.escape(n) for n in _STATE_NAMES if n != "DC")
_ABBR_RE = "|".join(sorted(_STATE_ABBR, key=len, reverse=True))
_NOT_CITY = (
    "In|On|At|From|To|Near|Of|For|And|Or|By|After|Before|Over|About|Plus|"
    "Including|Says|Said|That|This|The|A|An|As|If|When|While|With|Without|"
    "Inside|Outside|Beyond|Across|Along|Around|Against|Among|Behind|Between|"
    "During|Except|Into|Like|Off|Onto|Since|Through|Toward|Under|Until|Upon|"
    "Via|Within|According|Up|Down"
)
# City-ish left side: St. Louis, El Dorado, New York, Bow, York
_CITY = (
    r"(?!(?:" + _NOT_CITY + r")\s)"
    r"(?:(?:St\.|Mt\.|Ft\.|Ste\.|Fort|Los|Las|San|Santa|New|Des|El|La|Cape|"
    r"North|South|East|West|Mount|Port)\s+)*"
    r"[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*"
)

_CLAUSE = (
    r"which|who|whom|whose|that|while|although|because|if|as|after|before|"
    r"since|though|unless|until|when|where|whereas|including|according|citing|"
    r"whether|however|moreover|instead|pointing|arguing|saying|adding|calling|"
    r"noting|warning|showing|leaving|using|making|taking|given|based"
)
_VERB = (
    r"is|are|was|were|be|been|being|am|do|does|did|has|have|had|will|would|"
    r"can|could|may|might|must|shall|should|won|lost|failed|missed|said|says|"
    r"told|asked|went|came|left|kept|made|took|got|became|began"
)
# 1-2 word list item; skip clause openers and verb-led fragments
_ITEM = (
    rf"(?!(?:{_CLAUSE})\b)(?!(?:{_VERB})\b)[A-Za-z0-9][\w'’\-]*(?:\s+(?!(?:{_CLAUSE})\b)(?!(?:{_VERB})\b)[A-Za-z0-9][\w'’\-]*)?"
)
_WEEKDAY = r"Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"
_MONTH = r"January|February|March|April|May|June|July|August|September|October|November|December"

_SENTENCE_STARTERS = frozenset((
    "The", "A", "An", "This", "That", "These", "Those", "There", "Then",
    "But", "And", "However", "Meanwhile", "Later", "Today", "Tomorrow",
    "Yesterday", "Still", "Also", "Now", "Here", "Next", "Afterward",
    "After", "Before", "Once", "When", "While", "If", "Although",
    "Though", "Because", "Since", "Plus",
))


def join_wrapped_lines(text):
    """Turn newlines (and leftover wrapping) into single spaces so TTS doesn't pause."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n+", " ", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def soften_stress_caps(text):
    """Lowercase ALL-CAPS syllables in hyphenated respellings (HEG-seth -> heg-seth).

    Leaves space-separated letter spellings (O V H, B T C Pay) alone, and does
    not rewrite legitimate camelCase (iPhone, McDonald, OpenAI, CoreWeave, VMware).
    """
    def hyphen_repl(m):
        return re.sub(r"[A-Z]{2,}", lambda x: x.group(0).lower(), m.group(0))

    return re.sub(
        r"\b[A-Za-z]*[A-Z]{2,}[A-Za-z]*-[A-Za-z'’\-]+"
        r"|[A-Za-z'’]+-[A-Za-z'’\-]*[A-Z]{2,}[A-Za-z'’\-]*",
        hyphen_repl,
        text,
    )


def soften_commas(text):
    """Drop pauses for City, ST, short lists, and dates; keep real clause commas."""

    def city_abbr(m):
        city, abbr = m.group(1), m.group(2).upper().replace(".", "")
        return f"{city} {_STATE_ABBR.get(abbr, abbr)}"

    # York, ME / Washington, D.C. / Londonderry, NH
    text = re.sub(
        rf"\b({_CITY}),\s*({_ABBR_RE}|D\.C\.)(?!\w)",
        city_abbr,
        text,
    )
    # York, Maine / Bow, New Hampshire
    text = re.sub(
        rf"\b({_CITY}),\s*({_STATE_NAME_RE})\b",
        lambda m: f"{m.group(1)} {m.group(2)}",
        text,
    )
    # Sunday, November fifteenth
    text = re.sub(rf"\b({_WEEKDAY}),\s+({_MONTH})\b", r"\1 \2", text)
    # November 15, 2026
    text = re.sub(rf"\b({_MONTH})\s+(\d{{1,2}}(?:st|nd|rd|th)?),\s+(\d{{4}})\b", r"\1 \2 \3", text)

    def list_and(m):
        return f"{m.group(1)} {m.group(2)} {m.group(3)} {m.group(4)}"

    # apples, oranges, and pears  /  apples, oranges and pears
    # Do not touch appositives ("The men, two brothers and their cousin, were...").
    text = re.sub(
        rf"\b({_ITEM}),\s+({_ITEM}),?\s+(and|or)\s+({_ITEM})(?=[^,]*(?:[.;:!?]|$))",
        list_and,
        text,
        flags=re.I,
    )
    # Weather-style: Monday, sunny, high near 50
    text = re.sub(
        rf"\b({_WEEKDAY}),\s+([a-z][a-z\-]*(?:\s+[a-z][a-z\-]*)?),\s+((?:high|low) near \d+)",
        lambda m: f"{m.group(1)} {m.group(2)} {m.group(3)}",
        text,
        flags=re.I,
    )
    return text


def normalize_initialisms(text):
    """Compact dotted/spaced letter initialisms so edge-tts says them quickly.

    U.S., U. S. A., F.B.I., F B I, D.O.J. -> US, USA, FBI, DOJ.
    Plain 2-3 letter caps (already the fastest form) are left as-is.
    Word acronyms like NATO, NASA, OPEC stay words. Lowercase 'us' is untouched.
    """

    def compact_dotted(m):
        s = m.group(0)
        poss = "'s" if s.endswith("'s") or s.endswith("’s") else ""
        core = s[:-2] if poss else s
        letters = "".join(c for c in core if c.isupper())
        # Only restore a sentence period when the next word is a sentence starter.
        # "the U.S. The FBI" keeps the period; "the U.S. Embassy" does not.
        rest = text[m.end():] or ""
        mnext = re.match(r"\s+([A-Z][A-Za-z']*)", rest)
        if core.endswith(".") and mnext and mnext.group(1) in _SENTENCE_STARTERS:
            return letters + poss + "."
        return letters + poss

    # U.S.A. / F. B. I. / U.S.'s  (2-4 letters)
    text = re.sub(
        r"\b(?:[A-Z]\.\s*){1,3}[A-Z]\b\.?(?:['’]s)?",
        compact_dotted,
        text,
    )

    def compact_spaced(m):
        return "".join(c for c in m.group(0) if c.isupper())

    # F B I / U S / A I / C E O / M S A D  (2-4 single capital letters)
    text = re.sub(r"\b(?:[A-Z] ){1,3}[A-Z]\b", compact_spaced, text)
    return text


def _cap_sentences(text):
    return re.sub(r"(^|[.?!]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)

def speakable(text):
    """Normalize script text for edge-tts: line joins, city/list commas, pronunciations, initialisms."""
    text = join_wrapped_lines(text)
    text = soften_commas(text)
    for pat, rep in PRONUNCIATIONS: text = pat.sub(rep, text)
    text = soften_stress_caps(text)
    text = normalize_initialisms(text)
    return _cap_sentences(text)

ALLOWED_VOICES = frozenset(VOICES.values())  # only Ava and Andrew, Multilingual only
ANDREW_TRIES = 5   # Andrew: retry the same Multilingual voice with backoff
AVA_TRIES = 4      # Ava: retry; also the only fallback for Andrew

def _synth_once(v, text, rate, mp3, out):
    """One edge-tts attempt. Returns (ok, error_text)."""
    assert v in ALLOWED_VOICES, f"voice {v} is not allowed"
    try:
        r = subprocess.run(["edge-tts", "--voice", v, f"--rate={rate}", "--text", text, "--write-media", mp3], capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False, "edge-tts timed out"
    if r.returncode != 0:
        return False, (r.stderr.decode(errors="replace")[-300:] or f"exit {r.returncode}")
    sh(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-ar", str(SR), "-ac", "1", out])
    words = len(text.split())
    if words < 15 or dur(out) >= words / 4.0: return True, ""  # guard: edge-tts sometimes returns truncated audio with exit 0
    return False, f"truncated audio: {dur(out):.1f}s for {words} words"

def tts(voice, text, out, rate="+0%", label=""):
    """Render one line. Andrew: up to ANDREW_TRIES tries as en-US-AndrewMultilingualNeural, then Ava
    (en-US-AvaMultilingualNeural, +0%). Ava just retries. Never any other voice, never a non-Multilingual voice.
    Logs the voice actually used for every line. Returns the voice used."""
    import time
    text = speakable(text)
    mp3 = out + ".mp3"
    req = (voice or "ava").lower()
    if req not in VOICES:
        print(f"WARNING: unknown voice tag [{req}]{label}; using Ava instead", flush=True)
        req = "ava"
    plan = [(VOICES["andrew"], rate)] * ANDREW_TRIES + [(VOICES["ava"], "+0%")] * AVA_TRIES if req == "andrew" else [(VOICES["ava"], "+0%")] * (AVA_TRIES + 2)
    err, andrew_failed = "", False
    for i, (v, rt) in enumerate(plan):
        if i: time.sleep(min(60, 5 * 2 ** (min(i, 4) - 1)))  # back off on flaky edge-tts: 5, 10, 20, 40, 60s
        if v == VOICES["ava"] and req == "andrew" and not andrew_failed:
            andrew_failed = True
            print(f"WARNING: Andrew voice failed {ANDREW_TRIES} times{label}; falling back to Ava (en-US-AvaMultilingualNeural) for: {text[:80]!r}", flush=True)
        ok, err = _synth_once(v, text, rt, mp3, out)
        if ok:
            note = " (fallback from Andrew)" if (req == "andrew" and v == VOICES["ava"]) else ""
            print(f"voice: [{req}]{label} rendered as {v}{note}, attempt {i + 1}", flush=True)
            return v
        print(f"voice: [{req}]{label} attempt {i + 1} with {v} failed: {err.strip()[:200]}", flush=True)
    sys.exit(f"edge-tts failed on {text[:80]!r}: {err[-400:]}")

_SPEED = re.compile(r"(\d+)\s*(?:to\s*(\d+)\s*)?(?:mph|miles\s+(?:an|per)\s+hour)", re.I)
_WINDY = re.compile(r"(?:,\s*)?(?:\s*\band\s+)?(?:very\s+)?(?:breezy|windy|blustery)\b", re.I)
_HAS_WIND = re.compile(r"\bwind(?:s|y)?\b(?!\s+chill)|\bbreezy\b|\bblustery\b", re.I)

def _wind_speeds(text):
    speeds = []
    for m in _SPEED.finditer(text):
        speeds.append(int(m.group(1)))
        if m.group(2): speeds.append(int(m.group(2)))
    return speeds

def scrub_light_wind(text):
    """Omit wind unless a stated speed (including a range high or gusts) is 20 mph or more."""
    if not text: return text
    kept = []
    for part in re.split(r"(?<=\.)\s+", text.strip()):
        if not _HAS_WIND.search(part):
            kept.append(part.strip())
            continue
        speeds = _wind_speeds(part)
        if speeds and max(speeds) >= 20:
            kept.append(part.strip())
            continue
        cleaned = re.sub(
            r"(?:,|\.)?\s*(?:and\s+)?(?:with\s+(?:a\s+)?)?"
            r"(?:(?:calm|light(?:\s+and\s+variable)?|north(?:east|west)?|south(?:east|west)?|east|west|variable)\s+)*"
            r"winds?(?!\s+chill)"
            r"(?:(?!\bwind\s+chill)[^.])*",
            "", part, flags=re.I)
        cleaned = _WINDY.sub("", cleaned)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;")
        if cleaned and not re.fullmatch(r"\.+", cleaned):
            kept.append(cleaned)
    out = " ".join(kept)
    out = re.sub(r"\s+([.,])", r"\1", out)
    out = re.sub(r"\.\s*\.", ".", out)
    return re.sub(r"\s{2,}", " ", out).strip()

PRECIP = r"(?:rain|showers?|snow|flurries|drizzle|thunderstorms?|storms?|sleet|freezing rain|wintry mix|sprinkles|hail)"
PRECIP_RE = re.compile(r"\b" + PRECIP + r"\b", re.I)

def sky_family(s):
    s = (s or "").lower()
    if PRECIP_RE.search(s): return "precip"
    k = re.search(r"\b(cloudy|overcast|clouds)\b", s)
    c = re.search(r"\b(sunny|clear|sun)\b", s)
    if k and c: return "cloud" if k.start() < c.start() else "clear"
    if k: return "cloud"
    if c: return "clear"
    return None

def precip_prob(clause):
    c = clause.lower()
    if "slight chance" in c: return 20
    if re.search(r"\bchance\b", c): return 40
    if "likely" in c: return 65
    if PRECIP_RE.search(c): return 90
    return 0

def split_clauses(s):
    return [re.sub(r"^with\s+", "", x.strip(), flags=re.I) for x in re.split(r",?\s+then\s+|,\s+(?=with\b)", s) if x.strip()]

def parse_period(detailed, scrub):
    text = scrub(detailed or "")
    sents = [x.strip().rstrip(".") for x in re.split(r"(?<=\.)\s+", text.strip()) if x.strip()]
    clauses, wind, temps, pop = [], [], [], None
    for s in sents:
        if re.match(r"chance of precipitation", s, re.I):
            m = re.search(r"(\d+)\s*%", s); pop = int(m.group(1)) if m else None; continue
        if re.match(r"(new \w+ amounts|little or no|\w+ accumulation)", s, re.I): continue
        if re.search(r"\bwind|breezy|blustery|gust", s, re.I) and not PRECIP_RE.search(s) and sky_family(s) is None and not re.search(r"wind chill", s, re.I):
            wind.append(s); continue
        if re.search(r"wind chill", s, re.I):
            temps.append(s); continue
        for cl in split_clauses(s):
            if re.match(r"with\b", cl, re.I) and not PRECIP_RE.search(cl) and sky_family(cl) is None:
                temps.append(re.sub(r"^with\s+", "", cl, flags=re.I)); continue
            if re.match(r"(a |an )?(low|high)\b", cl, re.I):
                temps.append(cl); continue
            # 'Mostly cloudy, with a low around 37' split gives temp as separate clause starting 'with'
            mt = re.search(r",?\s*with ((?:a |an )?(?:low|high|temperatures?)\b.*)$", cl, re.I)
            if mt:
                temps.append(mt.group(1)); cl = cl[:mt.start()].strip()
            mt2 = re.search(r",?\s*((?:temperatures? (?:falling|rising))\b.*)$", cl, re.I)
            if mt2:
                temps.append(mt2.group(1)); cl = cl[:mt2.start()].strip()
            if cl: clauses.append(cl)
    return clauses, temps, wind, pop

def _spoken_clause(cl):
    t = cl.lower()
    t = re.sub(r"^chance\b(?! of)", "a chance of", t)
    t = re.sub(r"^slight chance\b(?! of)", "a slight chance of", t)
    t = re.sub(r"\s*(,\s*)?\b(and|with)\s+(areas of|patchy|areas of patchy)\s+fog\b", "", t)
    return re.sub(r"\s{2,}", " ", t).strip(" ,")

def period_parts(detailed, scrub):
    """-> (condition text without temps/wind, temps list, wind list)"""
    clauses, temps, wind, pop = parse_period(detailed, scrub)
    kept = []
    for cl in clauses:
        fam = sky_family(cl)
        if not kept:
            kept.append(cl); continue
        prev = kept[-1]; pf = sky_family(prev)
        if fam == "precip":
            if pf == "precip":
                # same precip continuing: keep only if the type changes (rain -> rain and snow) or it is a distinct later phase
                a = set(x.rstrip("s") for x in re.findall(PRECIP, prev.lower())); b = set(x.rstrip("s") for x in re.findall(PRECIP, cl.lower()))
                if a == b and abs(precip_prob(cl) - precip_prob(prev)) <= 15: continue
                kept.append(cl); continue
            if precip_prob(cl) < 30: continue
            kept.append(cl); continue
        if fam is None: continue
        if pf == "precip":
            # sky after precip: mention only if the precip was limited (chance / 'before') and not certain
            if precip_prob(prev) >= 60 and "before" not in prev.lower(): continue
            if fam == "cloud" and precip_prob(prev) >= 60: continue
            kept.append(cl); continue
        if fam == pf: continue
        kept.append(cl)
    if len(kept) >= 2 and sky_family(kept[0]) == "precip" and precip_prob(kept[0]) < 30 and (pop is None or pop < 30):
        kept = kept[1:]
    if len(kept) == 1 and sky_family(kept[0]) == "precip" and precip_prob(kept[0]) < 30:
        pass
    out = [_spoken_clause(c) for c in kept]
    body = ", then ".join(out)
    return body, temps, wind, pop

def _temps_txt(temps):
    t = []
    for x in temps:
        x = x[0].lower() + x[1:]
        if re.match(r"(high|low)\b", x): x = "a " + x
        t.append(x)
    return ", and ".join(t)

def describe_period(detailed, scrub, temps_override=None):
    body, temps, wind, pop = period_parts(detailed, scrub)
    if temps_override is not None: temps = temps_override
    s = body
    if temps: s += (", with " if s else "") + _temps_txt(temps)
    s = s + "." if s else ""
    if wind: s += " " + ". ".join(w[0].upper() + w[1:] for w in wind) + "."
    return s.strip()

def _hour(iso): return dt.datetime.fromisoformat(iso)

def _part_of_day(t, night):
    h = t.hour
    if night:
        if h >= 21 or h < 3: return "overnight"
        if h < 6: return "toward morning"
        return "later tonight"
    if h < 12: return "later in the morning"
    if h < 16: return "early in the afternoon"
    if h < 18: return "late in the afternoon"
    return "toward evening"

def _hprob(h):
    v = (h.get("probabilityOfPrecipitation") or {}).get("value")
    return v if v is not None else precip_prob(h.get("shortForecast", ""))

def _hfamily(h):
    f = sky_family(h["shortForecast"])
    if f == "precip" and _hprob(h) < 30: 
        # minor precip chance: classify by sky words if present, else treat as the non-precip sky
        s = re.sub(r".*chance (of )?(light |heavy )?" + PRECIP + r"( and " + PRECIP + r")?", "", h["shortForecast"], flags=re.I)
        return sky_family(s) or "minor"
    return f

def hourly_changes(hours, night):
    """Walk hourly periods; return list of (phrase, family) significant changes after the first hour."""
    if not hours: return None, []
    first = hours[0]
    cur = _hfamily(first)
    changes = []
    for h in hours[1:]:
        f = _hfamily(h)
        if f is None or f == "minor": continue
        if cur in (None, "minor"): cur = f; continue
        if f != cur:
            changes.append((h, f)); cur = f
    return first, changes

def now_sentence(hours, night, scrub):
    first, changes = hourly_changes(hours, night)
    if not first: return ""
    cond = _spoken_clause(scrub(first["shortForecast"]).strip())
    s = f"Right now it's about {first['temperature']} degrees"
    if cond: s += f" and {cond}" if not cond.startswith("a ") else f", with {cond}"
    s += "."
    if changes:
        h, f = changes[0]
        t = _hour(h["startTime"])
        when = _part_of_day(t, night)
        nxt = _spoken_clause(scrub(h["shortForecast"]).strip())
        if f == "cloud" and not PRECIP_RE.search(nxt): nxt = "clouds moving in" if nxt in ("cloudy", "mostly cloudy", "partly cloudy", "overcast") else nxt
        elif f == "clear" and nxt in ("clear", "mostly clear", "sunny", "mostly sunny"): nxt = "clearing skies" if night else "sunshine"
        s += f" Look for {nxt} {when}."
    return s

def day_summary(p, scrub):
    """Compact phrase for one day in the outlook: (condition, high, family, has_precip)."""
    body, temps, wind, pop = period_parts(p["detailedForecast"], scrub)
    short = p.get("shortForecast", "")
    fam = sky_family(body.split(", then ")[0]) if body else sky_family(short)
    hp = any(sky_family(c) == "precip" for c in body.split(", then "))
    w = ""
    if wind: w = ". " + ". ".join(x[0].upper() + x[1:] for x in wind)
    return {"name": p["name"], "cond": body, "high": p["temperature"], "fam": fam, "precip": hp, "wind": w}

def _highs_phrase(highs):
    lo, hi = min(highs), max(highs)
    if hi - lo <= 2: return f"highs near {round((lo + hi) / 2)}"
    return f"highs from {lo} to {hi}"

def group_days(days):
    """Group consecutive similar dry days (same sky family, highs within 6 degrees)."""
    groups = []
    for d in days:
        if groups:
            g = groups[-1]
            if (not d["precip"] and not g[0]["precip"] and d["fam"] == g[0]["fam"] and d["fam"] is not None
                    and max(x["high"] for x in g + [d]) - min(x["high"] for x in g + [d]) <= 6
                    and not d["wind"] and not any(x["wind"] for x in g)):
                g.append(d); continue
        groups.append([d])
    out = []
    for g in groups:
        names = [x["name"] for x in g]
        if len(g) == 1: label = names[0]
        elif len(g) == 2: label = f"{names[0]} and {names[1]}"
        else: label = f"{names[0]} through {names[-1]}"
        if len(g) == 1:
            phrase = f"{label}, {g[0]['cond']}, with a high near {g[0]['high']}{g[0]['wind']}."
        else:
            conds = [x["cond"] for x in g]
            # most common wording; ties go to the earliest day (deterministic, unlike set ordering)
            cond = max(conds, key=lambda c: (conds.count(c), -conds.index(c)))
            phrase = f"{label}, {cond}, with {_highs_phrase([x['high'] for x in g])}."
        out.append(phrase)
    return " ".join(out)

FULL_FORECAST_STAMP = "/workspace/newsfeed-private/last_full_forecast_date"

def build_weather_text(place, per, hourly, full, scrub=scrub_light_wind):
    """Broadcast-style forecast text from NWS periods (see README, Weather wording)."""
    night_now = bool(per) and not per[0].get("isDaytime", True)
    lines = [f"Here's your {place or 'local'} forecast from the National Weather Service."]
    now = now_sentence(hourly[:1], night_now, scrub)
    if now: lines.append(now)
    for x in per[:3]:  # rest of today/tonight, the next period, and the one after = the next ~24 hours
        d = describe_period(x["detailedForecast"], scrub)
        if d: lines.append(f"{x['name']}, {d}")
    if full:
        rest = [x for x in per[3:] if x.get("isDaytime")][:5]
        if rest:
            lines.append("Looking further ahead. " + group_days([day_summary(x, scrub) for x in rest]))
    txt = scrub(" ".join(lines).replace("mph", "miles an hour"))
    return re.sub(r"\s{2,}", " ", txt)

def nws_weather(loc):
    ua = {"User-Agent": "gumshoe-news (harry)"}
    get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=30))
    p = get(f"https://api.weather.gov/points/{loc['lat']:.4f},{loc['lon']:.4f}")["properties"]
    per = get(p["forecast"])["properties"]["periods"]
    hourly = get(p["forecastHourly"])["properties"]["periods"][:24]
    # First bulletin of the day gets the full 7-day; later ones only the next 24 hours.
    today = dt.date.today().isoformat()
    try: full = open(FULL_FORECAST_STAMP).read().strip() != today
    except FileNotFoundError: full = True
    txt = build_weather_text(loc.get("place"), per, hourly, full)
    if full and "--dry-run" not in sys.argv and "--weather" not in sys.argv: open(FULL_FORECAST_STAMP, "w").write(today)
    return txt, "NWS forecast for %s" % (loc.get("place") or "your location")

PRIVATE_LOC = os.environ.get("GUMSHOE_PRIVATE_LOC", os.path.join(os.path.dirname(ROOT), "newsfeed-private", "location.json"))
DEFAULT_LOC = {"lat": 42.8435, "lon": -71.3809, "place": "Londonderry, NH", "country": "US"}
def in_us(lat, lon):  # rough boxes: CONUS, Alaska, Hawaii, Puerto Rico
    return (24.4 <= lat <= 49.5 and -125 <= lon <= -66.8) or (51 <= lat <= 71.5 and -180 <= lon <= -129) or \
           (18.8 <= lat <= 22.4 and -160.5 <= lon <= -154.6) or (17.8 <= lat <= 18.6 and -67.4 <= lon <= -65.2)
def load_location():
    """Precise coords live ONLY in the private file (outside the public repo).
    Weather always uses Harry's real location (Dec 16, 2026): a saved reading older than 24 hours is still his last known
    real location and is used as-is (flagged loc["stale"]), never replaced by Londonderry. Only a missing or unreadable
    file falls back to Londonderry, NH. The Londonderry local-news rule lives only in local_news_place()."""
    try:
        loc = json.load(open(PRIVATE_LOC))
        loc["lat"], loc["lon"] = float(loc["lat"]), float(loc["lon"])
        try:
            age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(loc["updated_at"])
            loc["stale"] = age > dt.timedelta(hours=24)
        except Exception:
            loc["stale"] = False
        if loc["stale"]:
            print(f"location: saved reading is older than 24h; using last known real location {loc.get('place') or 'unknown'} for weather")
    except Exception as e:
        print(f"location: no usable saved location, using default Londonderry, NH ({e.__class__.__name__}: {e})")
        loc = dict(DEFAULT_LOC); loc["stale"] = False
    loc["abroad"] = (loc.get("country", "US").upper() != "US") or not in_us(loc["lat"], loc["lon"])
    return loc
def write_public_location(loc):
    json.dump({"place": "" if loc["abroad"] else loc.get("place", ""), "updated_at": loc.get("updated_at", dt.datetime.now(TZ).isoformat())},
              open(os.path.join(ROOT, "location.json"), "w"), indent=2)
# ---------- local news location (Harry, Dec 15, 2026) ----------
# Local news uses the current city only if it is a home base, a major city, or Harry's 2nd+ consecutive day there.
# Otherwise local news is for Londonderry, NH. Weather always uses the real current location.
LOCATION_HISTORY = os.path.join(os.path.dirname(PRIVATE_LOC), "location_history.json")
HOME_BASES = {("londonderry", "NH"), ("york", "ME"), ("juno beach", "FL")}
MAJOR_CITIES = {
    ("new york", "NY"), ("san francisco", "CA"), ("los angeles", "CA"), ("chicago", "IL"), ("boston", "MA"),
    ("washington", "DC"), ("seattle", "WA"), ("miami", "FL"), ("philadelphia", "PA"), ("atlanta", "GA"),
    ("houston", "TX"), ("dallas", "TX"), ("austin", "TX"), ("denver", "CO"), ("las vegas", "NV"), ("san diego", "CA"),
    ("paris", ""), ("london", ""), ("rome", ""), ("tokyo", ""),
}
_NYC_BOROUGHS = {"brooklyn", "queens", "bronx", "the bronx", "staten island", "manhattan", "nyc", "new york city"}
_CITY_ALIASES = {"washington dc": "washington", "washington d c": "washington", "dc": "washington", "sf": "san francisco", "la": "los angeles"}
LONDONDERRY = "Londonderry, NH"
_NO_STATE_DEFAULTS = {"londonderry": "NH", "york": "ME", "juno beach": "FL", "paris": "", "london": "", "rome": "", "tokyo": ""}

def normalize_place(place):
    """'Brooklyn, NY' -> ('new york', 'NY'); returns (city_key, state_abbr) for comparisons."""
    place = (place or "").strip()
    if not place: return ("", "")
    parts = [p.strip() for p in place.split(",")]
    city = parts[0]
    st = parts[1] if len(parts) > 1 else ""
    if len(st) != 2:
        st = next((k for k, v in _STATE_ABBR.items() if v.lower() == st.lower()), st)
    st = st.upper().replace(".", "")
    key = re.sub(r"[^a-z ]", "", city.lower().replace(".", "")).strip()
    key = re.sub(r"\s+", " ", key)
    key = _CITY_ALIASES.get(key, key)
    if key in _NYC_BOROUGHS: key, st = "new york", "NY"
    if not st and key in _NO_STATE_DEFAULTS: st = _NO_STATE_DEFAULTS[key]  # older records omitted the state
    if key == "washington" and st in ("DC", ""): st = "DC"
    return (key, st)

def _place_label(place):
    key, st = normalize_place(place)
    if key == "new york" and (place or "").split(",")[0].strip().lower() in _NYC_BOROUGHS: return "New York, NY"
    return place.strip()

def load_history(path=None):
    try: h = json.load(open(path or LOCATION_HISTORY))
    except Exception: h = {}
    return h if isinstance(h, dict) else {}

def save_history(h, path=None):
    p = path or LOCATION_HISTORY
    tmp = p + ".tmp"
    json.dump(dict(sorted(h.items())), open(tmp, "w"), indent=1); os.replace(tmp, p)

def _local_date(when):
    if when.tzinfo: when = when.astimezone()
    return when.date().isoformat()

def record_location(history, place, when):
    """Record city/state for the local calendar date of the observation. Latest observation of the day wins."""
    if place: history[_local_date(when)] = _place_label(place)
    return history

def seed_history_from_git(history):
    """Fill missing dates from the public location.json history in git (place + updated_at only, no coordinates)."""
    try:
        commits = subprocess.run(["git", "-C", ROOT, "log", "--reverse", "--format=%H", "--", "location.json"],
                                 capture_output=True, text=True, timeout=60).stdout.split()
    except Exception: return history
    for c in commits:
        try:
            raw = subprocess.run(["git", "-C", ROOT, "show", f"{c}:location.json"], capture_output=True, text=True, timeout=30).stdout
            j = json.loads(raw)
            place, upd = j.get("place", ""), j.get("updated_at", "")
            d = _local_date(dt.datetime.fromisoformat(upd)) if upd else ""
            if not place or not upd: continue
            try: d = _local_date(dt.datetime.fromisoformat(upd))
            except ValueError: continue  # unparseable old timestamp formats
            if d >= dt.date.today().isoformat(): continue  # today comes only from the private location file; a render's
                                                           # public location.json can carry the Londonderry fallback
            if d not in history or "," not in history[d]: history[d] = _place_label(place)  # later commit of the day wins
        except Exception: continue
    return history

def local_news_place(loc=None, today=None, history=None, seed=True, persist=True):
    """Choose the place for the Local News section.
    Returns dict {place, reason, current, abroad}. place is '' when abroad (local section is dropped then)."""
    if loc is None: loc = load_location()
    now = dt.datetime.now().astimezone()
    today = today or now.date()
    if loc.get("abroad"):
        return {"place": "", "reason": "abroad: weather and local sections are skipped", "current": "", "abroad": True}
    current = (loc.get("place") or "").strip()
    h = load_history() if history is None else dict(history)
    if seed: seed_history_from_git(h)
    try: obs = dt.datetime.fromisoformat(loc["updated_at"]).astimezone()
    except Exception: obs = None
    # Record today's city only from a real reading taken today. A stale reading (from an earlier day) or the
    # Londonderry default (no updated_at) must not be written in as today's city.
    if current and obs is not None and today == now.date() and obs.date() == today:
        h[today.isoformat()] = _place_label(current)
    if persist: save_history(h)
    if not current:
        return {"place": LONDONDERRY, "reason": "no current city known; default Londonderry, NH", "current": "", "abroad": False}
    key, st = normalize_place(current)
    label = _place_label(current)
    if (key, st) in HOME_BASES:
        return {"place": label, "reason": f"{label} is one of Harry's home bases", "current": label, "abroad": False}
    if (key, st) in MAJOR_CITIES or (key, "") in MAJOR_CITIES:
        return {"place": label, "reason": f"{label} is a major city", "current": label, "abroad": False}
    yday = (today - dt.timedelta(days=1)).isoformat()
    prev = h.get(yday, "")
    if prev and normalize_place(prev) == (key, st):
        return {"place": label, "reason": f"2nd+ consecutive day in {label} (also there on {yday})", "current": label, "abroad": False}
    why = f"was in {prev} on {yday}" if prev else "no record for the previous day"
    return {"place": LONDONDERRY, "reason": f"{label} is not a home base or major city, and not a 2nd consecutive day ({why}); default Londonderry, NH", "current": label, "abroad": False}

def drop_local(chapters):
    """Out of country: remove Weather and Local chapters entirely (and @weather lines in combined Open & Weather)."""
    out = []
    for ch in chapters:
        if ch["sting"] in ("weather", "local") or re.search(r"\blocal\b", ch["title"], re.I) or ch["title"].strip().lower() == "weather": continue
        ch["lines"] = [x for x in ch["lines"] if x[0] != "@weather"]
        ch["title"] = re.sub(r"\s*(&|and)\s*Weather\b", "", ch["title"], flags=re.I).strip() or "Open"
        out.append(ch)
    return out

def parse_script(path):
    meta, chapters, cur = {"sources": []}, [], None
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("//"): continue
        if line.startswith("# "):
            k, _, v = line[2:].partition(":"); meta[k.strip()] = v.strip()
        elif line.startswith("> source:"): meta["sources"].append(line.split(":", 1)[1].strip())
        elif line.startswith("## "):
            title, _, opts = line[3:].partition("|")
            o = dict(kv.strip().split("=", 1) for kv in opts.split(",") if "=" in kv)
            cur = {"title": title.strip(), "sting": o.get("sting", "open"), "lines": []}; chapters.append(cur)
        elif line == "@weather": cur["lines"].append(("@weather", ""))
        elif m := re.match(r"\[(\w+)\]\s*(.*)", line): cur["lines"].append((m.group(1).lower(), m.group(2)))
        elif cur and cur["lines"]: v, t = cur["lines"][-1]; cur["lines"][-1] = (v, t + " " + line)
    return meta, chapters

def render(script, slug, minutes, force_abroad=False, dry=False):
    meta, chapters = parse_script(script)
    loc = load_location()
    if force_abroad: loc["abroad"] = True
    if loc["abroad"]:
        chapters = drop_local(chapters)
        meta["sources"] = [x for x in meta["sources"] if not re.search(r"weather|NWS|location", x, re.I)]
    if not dry: write_public_location(loc)
    if dry:
        print("DRY RUN abroad=%s chapters:" % loc["abroad"], [c["title"] for c in chapters]); print("sources:", meta["sources"]); return None
    work = tempfile.mkdtemp(prefix="bulletin-"); parts, marks, t = [], [], 0.0
    gap = os.path.join(work, "gap.wav"); silence(0.45, gap)
    for ci, ch in enumerate(chapters):
        marks.append((t, ch["title"]))
        s = os.path.join(work, f"sting{ci}.wav"); make_sting(ch["sting"], s); parts.append(s); t += dur(s)
        for li, (v, text) in enumerate(ch["lines"]):
            if v == "@weather":
                text, src = nws_weather(loc); v = "ava"; meta["sources"].insert(0, src)
            f = os.path.join(work, f"c{ci}_{li}.wav"); tts(v, text, f, label=" chapter %d (%s) line %d" % (ci + 1, ch["title"], li + 1)); parts += [f, gap]; t += dur(f) + dur(gap)
    lst = os.path.join(work, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    md = os.path.join(work, "meta.txt")
    with open(md, "w") as m:
        m.write(f";FFMETADATA1\ntitle={meta['title']}\nartist=Gumshoe News Radio\nalbum=Gumshoe News Radio\n")
        ends = [x[0] for x in marks[1:]] + [t]
        for (st, ti), en in zip(marks, ends):
            m.write(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(st*1000)}\nEND={int(en*1000)}\ntitle={ti}\n")
    os.makedirs(os.path.join(ROOT, "episodes"), exist_ok=True)
    out = os.path.join(ROOT, "episodes", f"{slug}.mp3")
    sh(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", md, "-map_metadata", "1", "-map_chapters", "1",
        "-c:a", "libmp3lame", "-b:a", "64k", "-ac", "1", "-id3v2_version", "3", "-write_id3v1", "1", out])
    if os.path.exists(os.path.join(ROOT, "cover.jpg")):  # embed cover art
        tmp = out + ".tmp.mp3"
        sh(["ffmpeg", "-loglevel", "error", "-y", "-i", out, "-i", os.path.join(ROOT, "cover.jpg"), "-map", "0:a", "-map", "1:v", "-map_chapters", "0",
            "-c", "copy", "-id3v2_version", "3", "-metadata:s:v", "title=Cover", "-disposition:v", "attached_pic", tmp]); os.replace(tmp, out)
    total = dur(out)
    json.dump({"version": "1.2.0", "chapters": [{"startTime": round(s, 2), "title": ti} for s, ti in marks]},
              open(os.path.join(ROOT, "episodes", f"{slug}.chapters.json"), "w"), indent=1)
    shutil.rmtree(work)
    if minutes and abs(total / 60 - minutes) > minutes * 0.25: print(f"WARNING: {total/60:.1f} min vs target {minutes}")
    desc = meta.get("description", "") + "\n\nChapters:\n" + "\n".join(f"{int(s//60)}:{int(s%60):02d} {ti}" for s, ti in marks) + \
           "\n\nSources:\n" + "\n".join("- " + x for x in meta["sources"])
    reg = load_reg(); reg = [e for e in reg if e["slug"] != slug]
    reg.append({"slug": slug, "title": meta["title"], "pub": dt.datetime.now(TZ).isoformat(), "duration": round(total), "size": os.path.getsize(out), "description": desc})
    save_reg(reg); print(f"built {out} {total/60:.2f} min, {len(marks)} chapters"); return out

COORD = re.compile(r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}")
REG = os.path.join(ROOT, "episodes.json")
def load_reg(): return json.load(open(REG)) if os.path.exists(REG) else []
def save_reg(r): json.dump(r, open(REG, "w"), indent=1)

def prune(hours=24):
    reg = load_reg(); now = dt.datetime.now(TZ); keep = []
    for e in sorted(reg, key=lambda e: e["pub"], reverse=True):
        if keep and now - dt.datetime.fromisoformat(e["pub"]) > dt.timedelta(hours=hours):
            for ext in (".mp3", ".chapters.json"):
                p = os.path.join(ROOT, "episodes", e["slug"] + ext)
                if os.path.exists(p): os.remove(p)
            print("pruned", e["slug"])
        else: keep.append(e)
    save_reg(keep)

def build_feed(base=BASE):
    reg = sorted(load_reg(), key=lambda e: e["pub"], reverse=True); items = []
    for e in reg:
        ver = e["pub"][:16].replace(":", "").replace("-", "")
        items.append(f"""<item><title>{escape(e['title'])}</title><description>{escape(e['description'])}</description>
<content:encoded><![CDATA[{e['description'].replace(chr(10), '<br/>')}]]></content:encoded>
<enclosure url="{base}/episodes/{e['slug']}.mp3?v={ver}" length="{e['size']}" type="audio/mpeg"/>
<guid isPermaLink="false">gumshoe-{e['slug']}-{ver}</guid><pubDate>{email.utils.format_datetime(dt.datetime.fromisoformat(e['pub']))}</pubDate>
<itunes:duration>{e['duration']}</itunes:duration><itunes:explicit>false</itunes:explicit><itunes:episodeType>full</itunes:episodeType>
<podcast:chapters url="{base}/episodes/{e['slug']}.chapters.json?v={ver}" type="application/json+chapters"/></item>""")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<title>Gumshoe News Radio (Harry)</title><link>{base}/</link><language>en-us</language>
<atom:link href="{base}/feed.xml" rel="self" type="application/rss+xml"/>
<description>Private AM-radio-style news bulletins for Harry.</description>
<itunes:author>Gumshoe</itunes:author><itunes:explicit>false</itunes:explicit><itunes:block>Yes</itunes:block>
<itunes:image href="{base}/cover.jpg"/><image><url>{base}/cover.jpg</url><title>Gumshoe News Radio (Harry)</title><link>{base}/</link></image>
<itunes:category text="News"/><itunes:type>episodic</itunes:type>
{chr(10).join(items)}
</channel></rss>"""
    if COORD.search(xml): sys.exit("refusing to write feed.xml: coordinate-like string found")
    open(os.path.join(ROOT, "feed.xml"), "w").write(xml)
    import xml.dom.minidom; xml.dom.minidom.parse(os.path.join(ROOT, "feed.xml")); print("feed.xml written,", len(items), "episodes")

def publish(msg):
    os.chdir(ROOT); sh(["git", "pull", "-q", "--rebase", "--autostash"]); sh(["git", "add", "-A"])
    subprocess.run(["git", "-c", "user.name=hsverdlove", "-c", "user.email=hsverdlove@users.noreply.github.com", "commit", "-qm", msg])
    sh(["git", "push", "-q"])
    import time
    reg = sorted(load_reg(), key=lambda e: e["pub"], reverse=True)
    for _ in range(40):
        try:
            feed = urllib.request.urlopen(BASE + "/feed.xml?nocache=%d" % time.time(), timeout=20).read().decode()
            if f"gumshoe-{reg[0]['slug']}-{reg[0]['pub'][:16].replace(':', '').replace('-', '')}" in feed:
                break
        except Exception: pass
        time.sleep(10)
    else: sys.exit("feed did not update within ~7 min")
    for path in ["feed.xml"] + [f"episodes/{e['slug']}.mp3" for e in reg] + [f"episodes/{e['slug']}.chapters.json" for e in reg]:
        code = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", f"{BASE}/{path}"], capture_output=True, text=True).stdout
        print(code, path)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition", default="bulletin", help="slug part, e.g. drive")
    ap.add_argument("--minutes", type=float, default=0)
    ap.add_argument("--script", help="script.txt (default bulletins/<date>-<edition>/script.txt)")
    ap.add_argument("--date", default=dt.datetime.now(TZ).strftime("%Y-%m-%d"))
    ap.add_argument("--feed-only", action="store_true"); ap.add_argument("--publish", action="store_true")
    ap.add_argument("--keep-hours", type=float, default=24)
    ap.add_argument("--abroad", action="store_true", help="test: force out-of-country path (no Weather/Local)")
    ap.add_argument("--dry-run", action="store_true", help="parse + apply rules only; no audio, no feed, no publish")
    ap.add_argument("--local-place", action="store_true", help="print the Local News place (JSON: place, reason, current) and exit")
    ap.add_argument("--weather", choices=["full", "24h", "auto"], help="print the auto weather text and exit (does not touch the first-of-day stamp)")
    a = ap.parse_args(); slug = f"{a.date}-{a.edition}"
    if a.local_place:
        print(json.dumps(local_news_place(), indent=1)); sys.exit(0)
    if a.weather:
        loc = load_location()
        if loc["abroad"]: print("(abroad: weather skipped)"); sys.exit(0)
        if a.weather == "auto": print(nws_weather(loc)[0]); sys.exit(0)
        ua = {"User-Agent": "gumshoe-news (harry)"}
        get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=30))
        p = get(f"https://api.weather.gov/points/{loc['lat']:.4f},{loc['lon']:.4f}")["properties"]
        print(build_weather_text(loc.get("place"), get(p["forecast"])["properties"]["periods"], get(p["forecastHourly"])["properties"]["periods"][:24], a.weather == "full"))
        sys.exit(0)
    if not a.feed_only:
        render(a.script or os.path.join(ROOT, "bulletins", slug, "script.txt"), slug, a.minutes, a.abroad, a.dry_run)
        if a.dry_run: sys.exit(0)
    prune(a.keep_hours); build_feed()
    if a.publish: publish(f"Bulletin {slug}")

