import * as america from './america';
import * as bremu from './bremu';
import * as civity from './civity';
import * as danish from './danish';
import * as desiro from './desiro';
import * as diesel from './diesel';
import * as electric from './electric';
import * as emu from './emu';
import * as flirt from './flirt';
import * as hitachi from './hitachi';
import * as loco from './loco';
import * as networker from './networker';
import * as sprinter from './sprinter';
import * as tube from './tube';
import * as turbostar from './turbostar';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import specGeneric from './generic/spec.json';
import { SHAPES } from '../model/bogies';
import type { ClassArt } from '../model/types';

// Every class we can draw, by its TOPS class number, with the operators
// that run it. The shapes live in data/, one entry per class, measured
// from Commons side drawings and photos (see SOURCES.md); adding a class
// is adding an entry there and a line here.

/** A modern multiple unit with no class in particular, for anything we can't name (classes/generic/spec.json), on the commonest of the modern units' bogies. */
export const generic: ClassArt = { ...artFromSpec(specGeneric as unknown as DmuSpec, 'other', 'none'), gear: { shape: SHAPES['379'] } };

/** A class, the operators running it now, and those that ran it until a date (FLEET.md). */
const runs = (art: ClassArt, operators: string[], historical?: Record<string, string>): ClassArt => ({
  ...art,
  operators,
  ...(historical ? { historical } : {}),
});

export const fleet: Record<string, ClassArt> = {
  '43': runs(loco.class43, ['SR'], { GW: '2025-12-13' }),
  '57': runs(loco.class57, ['GW']),
  '67': runs(loco.class67, ['AW']),
  '68': runs(loco.class68, ['CH']),
  '73': runs(loco.class73, ['CS']),
  '91': runs(loco.class91, ['GR']),
  '92': runs(loco.class92, ['CS']),

  '139': runs(emu.class139, ['LM']),
  '150': runs(sprinter.class150, ['GW', 'NT', 'AW', 'LM']),
  '153': runs(sprinter.class153, ['AW', 'SR']),
  '155': runs(sprinter.class155, ['NT']),
  '156': runs(sprinter.class156, ['NT', 'SR']),
  '158': runs(sprinter.class158, ['GW', 'NT', 'EM', 'SR', 'AW', 'SW']),
  '159': runs(sprinter.class159, ['SW']),
  '165': runs(networker.class165, ['GW', 'CH']),
  '166': runs(networker.class166, ['GW']),
  '168': runs(turbostar.class168, ['CH']),
  '170': runs(turbostar.class170, ['XC', 'NT', 'EM', 'SR'], { AW: '2024-01-29', LM: '2023-05' }),
  '171': runs(turbostar.class171, ['SN']),
  '172': runs(turbostar.class172, ['LM']),
  '175': runs(diesel.class175, ['GW'], { AW: '2023-12' }),
  '180': runs(bremu.class180, ['GC']),
  '185': runs(desiro.class185, ['TP']),
  '195': runs(civity.class195, ['NT']),
  '196': runs(civity.class196, ['LM']),
  '197': runs(civity.class197, ['AW']),
  '220': runs(bremu.class220, ['XC']),
  '221': runs(bremu.class221, ['XC', 'GC'], { VT: '2024-12-14' }),
  '222': runs(bremu.class222, ['EM', 'LD']),
  '230': runs(emu.class230, ['AW', 'GW']),
  '231': runs(flirt.class231, ['AW']),

  '318': runs(bremu.class318, ['SR']),
  '319': runs(bremu.class319, [], { NT: '2024-01-02' }),
  '320': runs(bremu.class320, ['SR']),
  '323': runs(electric.class323, ['NT'], { LM: '2024-09-29' }),
  '331': runs(electric.class331, ['NT']),
  '333': runs(emu.class333, ['NT']),
  '334': runs(emu.class334, ['SR']),
  '345': runs(electric.class345, ['XR']),
  '350': runs(desiro.class350, ['LM']),
  '357': runs(electric.class357, ['CC']),
  '360': runs(desiro.class360, ['EM']),
  '375': runs(electric.class375, ['SE']),
  '376': runs(electric.class376, ['SE']),
  '377': runs(electric.class377, ['SN', 'SE']),
  '378': runs(electric.class378, ['LO']),
  '379': runs(electric.class379, ['GN'], { LE: '2022-02' }),
  '380': runs(desiro.class380, ['SR']),
  '385': runs(emu.class385, ['SR']),
  '387': runs(electric.class387, ['GW', 'GN', 'GX', 'HX', 'SN'], { CC: '2022' }),
  '390': runs(bremu.class390, ['VT']),
  '395': runs(emu.class395, ['SE']),
  '397': runs(electric.class397, ['TP']),
  '398': runs(emu.class398, ['AW']),
  '399': runs(emu.class399, ['SJ']),
  '444': runs(desiro.class444, ['SW']),
  '450': runs(desiro.class450, ['SW']),
  '455': runs(bremu.class455, [], { SW: '2026-03-20' }),
  '456': runs(bremu.class456, [], { SW: '2022-01-17' }),
  '458': runs(emu.class458, ['SW']),
  '465': runs(bremu.class465, ['SE']),
  '466': runs(bremu.class466, ['SE']),
  '484': runs(emu.class484, ['IL']),
  '507': runs(bremu.class507, [], { ME: '2024-11-28' }),
  '508': runs(bremu.class508, [], { ME: '2024-01-16' }),
  '700': runs(desiro.class700, ['TL']),
  '701': runs(electric.class701, ['SW']),
  '707': runs(desiro.class707, ['SE']),
  '710': runs(electric.class710, ['LO']),
  '717': runs(desiro.class717, ['GN']),
  '720': runs(electric.class720, ['LE', 'CC']),
  '730': runs(electric.class730, ['LM']),
  '745': runs(flirt.class745, ['LE']),
  '755': runs(flirt.class755, ['LE']),
  '756': runs(flirt.class756, ['AW']),
  // GW never carried passengers with them (returned April 2023), kept on purpose.
  '769': runs(bremu.class769, ['NT'], { AW: '2023-05-19', GW: '2023-04' }),
  '777': runs(emu.class777, ['ME']),

  '800': runs(hitachi.class800, ['GW', 'GR']),
  '801': runs(hitachi.class800, ['GR']),
  '802': runs(hitachi.class800, ['GW', 'TP', 'HT']),
  '803': runs(hitachi.class800, ['LD']),
  '805': runs(hitachi.class800, ['VT']),
  '807': runs(hitachi.class800, ['VT']),
  '810': runs(hitachi.aurora, ['EM']),
  // Not a TOPS class: Caltrain's (CT) Stadler double-deckers.
  KISS: runs(electric.kiss, ['CT']),
  // BART's Fleet of the Future.
  FOTF: runs(america.classFOTF, ['BA']),
  // San Francisco Muni's light rail.
  LRV4: runs(america.classLRV4, ['MUNI']),
  CALIFORNIA: runs(america.classCalifornia, ['MUNI']),
  POWELLHYDE: runs(america.classPowellHyde, ['MUNI']),
  POWELLMASON: runs(america.classPowellMason, ['MUNI']),
  // SMART's diesel trains, north of it.
  DMU: runs(america.classDMU, ['SMART']),
  // The Capitol Corridor, from San Jose to Sacramento.
  CALCAR: runs(america.classCalCar, ['CCJPA']),
  // VTA's light rail, in San Jose.
  900: runs(america.class900, ['VTA']),
  // The New York subway's.
  R62: runs(america.classR62, ['NYCT']),
  R62A: runs(america.classR62A, ['NYCT']),
  R46: runs(america.classR46, ['NYCT']),
  R68: runs(america.classR68, ['NYCT']),
  R142: runs(america.classR142, ['NYCT']),
  R142A: runs(america.classR142A, ['NYCT']),
  R143: runs(america.classR143, ['NYCT']),
  R160: runs(america.classR160, ['NYCT']),
  R179: runs(america.classR179, ['NYCT']),
  R188: runs(america.classR188, ['NYCT']),
  R211: runs(america.classR211, ['NYCT']),
  R211S: runs(america.classR211S, ['NYCT']),
  // New York's commuter railroads': Metro-North (MNR) and the Long Island Rail Road (LIRR).
  M7: runs(america.classM7, ['LIRR']),
  M7A: runs(america.classM7A, ['MNR']),
  M8: runs(america.classM8, ['MNR']),
  M9: runs(america.classM9, ['LIRR']),
  C3: runs(america.classC3, ['LIRR']),
  // Boston's.
  '0700': runs(america.class0700, ['MBTA']),
  1400: runs(america.class1400, ['MBTA']),
  1700: runs(america.class1700, ['MBTA']),
  1800: runs(america.class1800, ['MBTA']),
  1900: runs(america.class1900, ['MBTA']),
  CTC4: runs(america.classCTC4, ['MBTA']),
  CTC5: runs(america.classCTC5, ['MBTA']),
  PCC: runs(america.classPCC, ['MBTA']),
  TYPE7: runs(america.classType7, ['MBTA']),
  TYPE8: runs(america.classType8, ['MBTA']),
  TYPE9: runs(america.classType9, ['MBTA']),
  // Amtrak's (AMTK).
  ALC42: runs(america.classALC42, ['AMTK']),
  ACS64: runs(america.classACS64, ['AMTK']),
  AMFLEET1: runs(america.classAmfleet1, ['AMTK']),
  AMFLEET2: runs(america.classAmfleet2, ['AMTK']),
  VIEWLINER2: runs(america.classViewliner2, ['AMTK']),
  P42DC: runs(america.classP42DC, ['AMTK']),
  SUPERLINER: runs(america.classSuperliner, ['AMTK']),
  AVELIA: runs(america.classAvelia, ['AMTK']),
  VENTURE: runs(america.classVenture, ['AMTK']),
  HORIZON: runs(america.classHorizon, ['AMTK']),
  SURFLINER: runs(america.classSurfliner, ['AMTK']),
  // Denmark's: DSB's S-tog.
  EB: runs(danish.classEB, ['DSB']),
  ER: runs(danish.classER, ['DSB']),
  SA: runs(danish.classSA, ['DSB']),
  SE: runs(danish.classSE, ['DSB']),
  MF: runs(danish.classMF, ['DSB']),
  // And Skånetrafiken's trains over the Øresund bridge.
  X31K: runs(danish.classX31K, ['SKANETRAFIKEN']),
  // Denmark's local railways' diesels.
  LINT41: runs(danish.classLINT41, ['LOKALTOG', 'DSB']),
  IC2: runs(danish.classIC2, ['LOKALTOG']),
  MQ: runs(danish.classMQ, ['DSB']),
  // London's own railways, by the names their stock goes by: the Underground's (LT).
  1972: runs(tube.class1972, ['LT']),
  1973: runs(tube.class1973, ['LT']),
  1992: runs(tube.class1992, ['LT']),
  '1992WC': runs(tube.class1992WC, ['LT']),
  1995: runs(tube.class1995, ['LT']),
  1996: runs(tube.class1996, ['LT']),
  2009: runs(tube.class2009, ['LT']),
  2024: runs(tube.class2024, ['LT']),
  S7: runs(tube.classS7, ['LT']),
  S8: runs(tube.classS8, ['LT']),
  // The Docklands Light Railway's (DL, our own letters: it isn't in the national timetable).
  B07: runs(tube.classB07, ['DL']),
  B23: runs(tube.classB23, ['DL']),
  B92: runs(tube.classB92, ['DL']),
  // London Trams' (TM, ours likewise).
  CR4000: runs(tube.classCR4000, ['TM']),
  VARIO: runs(tube.classVario, ['TM']),
};
