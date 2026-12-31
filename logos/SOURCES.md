# Logos and wordmarks

The operators' own artwork, and marks drawn here, laid on the trains where
the real ones carry them (`Livery.branding`, `pipeline/branding.ts`). Each
file is one piece of artwork as an SVG; Blender builds it from the SVG's
curves (`pipeline/blender/branding.py`), so it stays sharp at any render size.

The first set (one per operator, named by ATOC code) was copied from the
Trainiac app (`apps/mobile/assets/operators/`, made by its
`scripts/fetch-operator-logos.ts`), which downloaded each file below and
optimised it with SVGO. Those were fitted to the app's dark badge tiles, so
most are recoloured white: a placement gives the colour the train wears
(`color`). A mark made of one of these files (its shapes in other colours,
some of them alone, or set on one line) is made as a train is built, by
`liveries/marks.ts`, and has no file here. Add others (a wordmark, a class's
own emblem, "First class") as `<ATOC>-<what>.svg`, listed below.

The logos are trademarks of their operators and are used only to depict
the real trains. Files marked "Fair use" are non-free on English
Wikipedia; files marked public domain are below the threshold of
originality there, which does not affect their trademark status.

| Code | File | Hosted on | Licence |
| ---- | ---- | --------- | ------- |
| GW | [Great Western Railway (2015) logo.svg](https://commons.wikimedia.org/wiki/File:Great_Western_Railway_(2015)_logo.svg) | Commons | Public domain |
| GR | [LNER Logo 2019.svg](https://commons.wikimedia.org/wiki/File:LNER_Logo_2019.svg) | Commons | CC BY-SA 4.0 |
| VT | [Avanti West Coast Logo.svg](https://en.wikipedia.org/wiki/File:Avanti_West_Coast_Logo.svg) | English Wikipedia | PD |
| XC | [CrossCountryTrains.svg](https://en.wikipedia.org/wiki/File:CrossCountryTrains.svg) | English Wikipedia | PD |
| TP | [TransPennineExpress.svg](https://en.wikipedia.org/wiki/File:TransPennineExpress.svg) | English Wikipedia | Fair use |
| NT | [Northern Trains.svg](https://en.wikipedia.org/wiki/File:Northern_Trains.svg) | English Wikipedia | PD |
| SN | [SouthernRailwayLogo.svg](https://en.wikipedia.org/wiki/File:SouthernRailwayLogo.svg) | English Wikipedia | Fair use |
| TL | [Thameslink-logo.svg](https://commons.wikimedia.org/wiki/File:Thameslink-logo.svg) | Commons | CC0 |
| SE | [Southeastern logo (2014–present).svg](https://commons.wikimedia.org/wiki/File:Southeastern_logo_(2014%E2%80%93present).svg) | Commons | Public domain |
| SW | [SouthWesternRailway.svg](https://en.wikipedia.org/wiki/File:SouthWesternRailway.svg) | English Wikipedia | Fair use |
| LE | [AbellioEastAnglia.svg](https://en.wikipedia.org/wiki/File:AbellioEastAnglia.svg) | English Wikipedia | PD |
| CC | [C2c logo.svg](https://commons.wikimedia.org/wiki/File:C2c_logo.svg) | Commons | Public domain |
| CH | [ChilternRailwaysLogo.svg](https://en.wikipedia.org/wiki/File:ChilternRailwaysLogo.svg) | English Wikipedia | PD |
| EM | [East Midlands Railway logo.svg](https://en.wikipedia.org/wiki/File:East_Midlands_Railway_logo.svg) | English Wikipedia | PD |
| XR | [Elizabeth line roundel.svg](https://commons.wikimedia.org/wiki/File:Elizabeth_line_roundel.svg) | Commons | Public domain |
| SR | [ScotRail logo.svg](https://en.wikipedia.org/wiki/File:ScotRail_logo.svg) | English Wikipedia | Fair use |
| AW | [Transport wales logo18.svg](https://commons.wikimedia.org/wiki/File:Transport_wales_logo18.svg) | Commons | Public domain |
| ME | [Merseyrail logo.svg](https://commons.wikimedia.org/wiki/File:Merseyrail_logo.svg) | Commons | Public domain |
| LO | [Overground roundel.svg](https://commons.wikimedia.org/wiki/File:Overground_roundel.svg) | Commons | Public domain |
| GX | [GatwickExpress2016.svg](https://en.wikipedia.org/wiki/File:GatwickExpress2016.svg) | English Wikipedia | PD |
| HX | [HeathrowExpress.svg](https://en.wikipedia.org/wiki/File:HeathrowExpress.svg) | English Wikipedia | Fair use |
| GC | [GrandCentralVector.svg](https://en.wikipedia.org/wiki/File:GrandCentralVector.svg) | English Wikipedia | Fair use |
| HT | [HullTrainsLogo.svg](https://en.wikipedia.org/wiki/File:HullTrainsLogo.svg) | English Wikipedia | PD |
| CS | [CaledonianSleeper.svg](https://en.wikipedia.org/wiki/File:CaledonianSleeper.svg) | English Wikipedia | Fair use |
| LM | [West Midlands Railway full logo.svg](https://en.wikipedia.org/wiki/File:West_Midlands_Railway_full_logo.svg) | English Wikipedia | Fair use |
| IL | [IslandLineFirst.svg](https://en.wikipedia.org/wiki/File:IslandLineFirst.svg) | English Wikipedia | PD |
| GN | [GreatNorthernLogo.svg](https://en.wikipedia.org/wiki/File:GreatNorthernLogo.svg), tidied (ids and Illustrator markup dropped) | English Wikipedia | PD (textlogo) |
| CT | [Caltrain logo.svg](https://commons.wikimedia.org/wiki/File:Caltrain_logo.svg), recoloured to the photos: the cab's red circle, near-black "Cal" | Commons | Public domain (text logo); Caltrain's trademark |
| SMART | [Sonoma-Marin Area Rail Transit logo.svg](https://commons.wikimedia.org/wiki/File:Sonoma-Marin_Area_Rail_Transit_logo.svg), in the colours of its trains | Commons | Public domain |

## Made of those files before `liveries/marks.ts`

| File | Made of | Licence |
| ---- | ------- | ------- |
| SE-wordmark.svg, SE-light.svg | SE.svg with "south" white, as carried on the navy trains | as SE |
| GX-big-top.svg, GX-big-foot.svg | GX.svg's letters fitted to the 387's measured 3.40 x 1.94 m "GX", less the window band (1.73-2.90 m) laid over their middle: the tops and the feet | as GX |
| LE-wordmark.svg | LE.svg with its outlines flattened into simple polygons (Blender's importer leaves its self-crossing "g" unfilled) | as LE |
| SW-wordmark.svg, SW-wordmark-navy.svg | the glyphs of SW.svg set on one line, arrow first, as the bodyside carries them; white for the cab car, navy (#1C273B) for car 2 | as SW |
| ME-roundel.svg | ME.svg's disc and M alone, in the colours the 507/508 front carries (classes/507 samples) | as ME |
| NT-n.svg | NT.svg's roundel alone (the disc with the n cut out) | as NT |

## Drawn here

Nothing in these is traced off a photograph's pixels. "Drawn by us": straight
and curved shapes of our own, a photograph of the train beside them. "Inter
outlines": letters of Inter as Blender ships it, and "STIX outlines": letters
of STIX Two Text, both under the SIL Open Font License 1.1, turned into
outlines (Blender fills only outlines, and one that crosses itself loses
parts, so they are drawn clean). The marks they show are their owners';
London's are left off by `TFL_MARKS` in `liveries/tfl.ts`.

| File | What it is | How |
| ---- | ---------- | --- |
| AW-67-DB.svg | the DB badge on the 67's side: its frame drawn by us, its letters Inter | Inter outlines |
| AW-67025.svg, CH-68022.svg, CS-73967.svg, CS-92014.svg, GR-91127.svg, SR-43012.svg | the locomotives' numbers | Inter outlines |
| AW-metro.svg | the three red chevrons and Metro as the 398's and 756's sides carry them | drawn by us |
| CABLE-*.svg | what is painted on San Francisco's cable cars: street names, signs, numbers | drawn by us, in outlines of Cinzel and Overlock (SIL Open Font License 1.1) |
| CALCAR-*.svg | the California Cars' numbers | Cinzel outlines |
| CT-308.svg, CT-308-grey.svg | the KISS's unit number, in the cab-side white and the far-end grey | Inter outlines |
| CT-dest.svg | the KISS's LED sign ("622 TAMIEN", as photographed on 330), a 5x7 dot matrix | drawn by us |
| CT-lamps.svg | the two lamps in the black over the KISS's sign | drawn by us |
| DL-roundel.svg, DL-roundel-B23.svg, DL-roundel-plain.svg | the DLR's roundel as the B07's and B23's sides carry it, and without its letters as on the B23's face | drawn by us |
| DL-no-*.svg, DL-web.svg | the DLR's car numbers and tfl.gov.uk/dlr, after those on 120 and 211 | drawn by us |
| DL-dest-*.svg | the DLR's destinations in dots, likewise | drawn by us |
| EM-connect.svg, EM-east.svg, EM-front.svg, EM-luton.svg | EMR CONNECT, EAST MIDLANDS RAILWAY, EMR and LUTON AIRPORT EXPRESS as the 360 carries them | Inter outlines |
| EM-intercity.svg, EM-railway-line.svg, EM-regional.svg | EMR INTERCITY, EAST MIDLANDS RAILWAY and EMR REGIONAL as the 222, 810, 158 and 170 carry them | Inter outlines |
| first-class.svg | "First Class" in a white box with a black frame (379018) | Inter outlines |
| GC-bodyside.svg | Grand Central's winged disc and the name under it, as the 180s and 221s carry it (221142) | drawn by us |
| GN-label.svg | the 717's bodyside label: "Great Northern" in a dark purple box with a two-blue pennant (717023) | Inter outlines |
| GR-azuma.svg | AZUMA as on the 800 and 801 | drawn by us |
| GW-57605-plate.svg | the 57's nameplate, "Totnes Castle", its frame drawn by us | Inter outlines |
| GW-text.svg | "Great Western Railway" in a serif italic | STIX outlines |
| GX-text.svg | GATWICK EXPRESS along the 387's side | Inter outlines |
| HT-paragon.svg, HT-plate.svg | the Paragon badge and 802303's plate, "Land of Green Ginger", as the 802's side and nose carry them, their frames drawn by us | Inter outlines |
| HX-roundel.svg | the Heathrow Express roundel: a ring and an hourglass X | drawn by us |
| HX-door.svg, HX-logo.svg | the same roundel with "Heathrow Express" | Inter outlines |
| IL-front.svg, IL-line.svg | Island Line's name and arrow, in two lines on the 484's front and on one line on its side | Inter outlines, made heavier; the arrow drawn by us |
| LD.svg | lumo as on the 803 and 222 | drawn by us |
| LD-222605.svg | "222 605" as 222605 carries it on its skirt | Inter outlines |
| LIRR-*.svg, MNR-*.svg | the car numbers of the Long Island Rail Road and Metro-North | Inter outlines |
| LM-bletchley.svg, LM-marston.svg | "Bedford-Bletchley" and "Marston Vale" as 150139 carries them | Inter outlines |
| LM-northwestern.svg | London Northwestern Railway's mark as the 350 carries it: the W drawn by us, three lines of lettering | Inter outlines |
| LM-W.svg | the W alone | drawn by us |
| LT-roundel.svg, LT-roundel-plain.svg | the Underground's roundel, a ring and a bar with UNDERGROUND on it, to the proportions of the one on car 205 ([line scan by Daniel Lu](https://commons.wikimedia.org/wiki/File:London_Underground_Piccadilly_line_1973_Tube_Stock_line_scan_profiles_01_dllu.jpg)), and without the word as on the 2024's end door | drawn by us |
| LT-no-*.svg | the Underground's car numbers, their figures after those on car 205, the 1995 and 1996 Stock's as strokes and arcs after their own photographs | drawn by us, from no font file |
| LT-line-*.svg | lines' names as their trains carry them (the Jubilee's plate, the Victoria's strip, the Bakerloo's board; the Northern's plate) | drawn by us; the Jubilee's and Northern's plates path by path after the lettering on photographs, from no font file |
| LT-dest-*.svg, LT-set-*.svg | destinations and set numbers in dots, each line as tall, as wide and as thick as on photographs of its train; the Bakerloo's destination in letters | drawn by us |
| sticker-door-obstruction.svg | the "Obstructing the doors" caution at a door's meeting edge: a person between two closing leaves in a warning triangle over its words, 70 x 153 mm; the design is as carried on the real trains | drawn by us: the words in Hammersmith One (SIL OFL) |
| sticker-door-teeth-left.svg, sticker-door-teeth-right.svg | the yellow strip with black teeth below it on the left and right leaf, 70 x 453 mm, the teeth pointing at the meeting edge | drawn by us |
| sticker-door-sliding.svg | "Caution / Sliding doors", 130 x 58 mm (as measured on 1995 and 1996 photos; TfL's general drawing has 52), on a door's wide panel; the words are probable, being too small to read in photographs | drawn by us: the words in Hammersmith One (SIL OFL) |
| sticker-wheelchair.svg | the white wheelchair symbol on blue, 130 x 150 mm, on the doors of an accessible car | drawn by us |
| sticker-warning.svg | the general warning sign | symbol from [ISO 7010 W001](https://commons.wikimedia.org/wiki/File:ISO_7010_W001.svg) on Commons, public domain |
| sticker-electricity.svg | the electricity warning on a yellow label | symbol from [ISO 7010 W012](https://commons.wikimedia.org/wiki/File:ISO_7010_W012.svg) on Commons, public domain |
| MBTA-*.svg | the car numbers of Boston's trains, some on a plate drawn by us | Inter outlines |
| ME-bike.svg | the bicycle sign on the 777 | drawn by us |
| MUNI-dest.svg, MUNI-do-not-pass.svg, MUNI-door.svg | the LRV4's destination in dots, the warning over its bumper, and the shapes on its doors' glass | drawn by us, the warning in Inter outlines |
| MUNI-2138B.svg | 2138's number over its windscreen | Inter outlines |
| NYCT-*.svg | the number plates of New York's subway cars | Inter outlines on a plate drawn by us |
| PCC-*.svg | the Mattapan trolleys' sign and numbers | the sign in Inter outlines on a plate drawn by us, the numbers in Besley outlines (SIL Open Font License 1.1) |
| SE-city-beam.svg | CITY BEAM and its skyline as the 707 carries them | drawn by us |
| SE-javelin.svg, SE-runner.svg | the 395's Javelin lettering and athlete | drawn by us |
| SMART-*.svg | the car numbers of SMART's trains | Inter outlines |
| SN-first.svg | "First class" as the 377 and 171 carry it | Inter outlines |
| SR-inter7city.svg | the Inter7City lettering, its dotted 7 drawn by us | Inter outlines |
| SR-skyline.svg | the skyline on the near side of an Inter7City power car (castle, horseman on his rock, tower, crane, arch), drawn beside [43147 ScotRail Inter 7 Cities HST Set at Perth.jpg](https://commons.wikimedia.org/wiki/File:43147_ScotRail_Inter_7_Cities_HST_Set_at_Perth.jpg) (kitmasterbloke) | drawn by us |
| Stadler.svg | the builder's name on the KISS's skirt | Inter outlines |
| SW-701-number.svg, XR-345-number.svg | the 701's and the 345's numbers | Inter outlines |
| SW-arrow.svg | South Western Railway's arrow | drawn by us |
| SW-arterio.svg | Arterio as the 701 carries it, its A drawn by us | Inter outlines |
| SW-roundel.svg | SW over the arrow and R, the arrow drawn by us | Inter outlines |
| TM-roundel.svg | the trams' roundel with TRAMS on its bar, as on 2545 and 2552 | drawn by us |
| TM-no-*.svg | the trams' numbers | drawn by us |
| TM-dest-*.svg, TM-side-*.svg | the trams' destinations in dots, likewise | drawn by us |
| TM-card*.svg, TM-warning-*.svg | the running-number cards and warning stickers on the Variobahns' fronts | drawn by us |
| US-flag.svg | the flag on New York's subway cars | drawn by us |
| VT-1.svg | the 1 in its ring by Avanti's first class windows | drawn by us |
| VTA-*.svg | the car numbers of VTA's light rail | Inter outlines |
| XC-web.svg | crosscountrytrains.co.uk | Inter outlines |
| SJ.svg | SUPERTRAM as the 399s carry it under the number and low on the middle car: block letters of our own, drawn on a grid with the photographs beside us | drawn by us |
| DSB.svg | DSB's hexagon on the front of the S-trains | Commons "DSB company logo.svg", public domain (a trademark of DSB) |
| DSB-S.svg | the S-tog's red hexagon in the front's sign box | drawn by us |
| DOT.svg | "DOT", the Zealand ticket brand, beside DSB's hexagon on the sides | drawn by us |
| DSB-pram-wheelchair.svg | the pram and wheelchair signs beside the end car's door | drawn by us |
| DSB-sign.svg, DSB-sign-bar.svg | the S-tog's blank line box over the screen and the bar under it | drawn by us |
| DSB-cab-lamp.svg | the lamp seen through the IC3's and IR4's screen, at its top | drawn by us |
| DSB-pram.svg | the pram sign on a passenger door's glass | drawn by us |
| Lokaltog.svg | "Lokaltog" in its bracket, beside DOT on the sides | drawn by us: the word in Inter (SIL OFL), the bracket after the photographs |
| Lokaltog-L.svg | the white L on its blue square on the front | drawn by us |
| DSB-top-lamp.svg | the third headlamp over the windscreen, drawn unlit | drawn by us |
| DSB-line-C.svg | the line letter in the box over the windscreen (C, one of the SA's lines) | drawn by us |
