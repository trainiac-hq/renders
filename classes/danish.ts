import type { ClassArt } from '../model/types';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import specEB from './EB/spec.json';
import specER from './ER/spec.json';
import specX31K from './X31K/spec.json';
import specMF from './MF/spec.json';
import specSA from './SA/spec.json';
import specSE from './SE/spec.json';
import specLINT41 from './LINT41/spec.json';
import specMQ from './MQ/spec.json';
import specIC2 from './IC2/spec.json';

// Denmark's trains, built from their measured specs (classes/<code>/spec.json)
// with the same builder as the diesels.

const sa = artFromSpec(specSA as unknown as DmuSpec, 'other', 'DSB');
// The train is eight cars (SA, SB, SC, SD and back again); four are drawn, which fills
// every view. The second (SB) carries the pantograph, and the next two are like it without.
const sc = { ...sa.next, roof: sa.next.roof?.filter((item) => item.kind !== 'pantograph') };

/** DSB's S-tog class SA: short cars 0.4 m apart, each axle a single one (`wheelbase` 0). */
export const classSA: ClassArt = { ...sa, more: [sc, sc], gap: 0.4, doorSeal: 0.04 };

const mf = artFromSpec(specMF as unknown as DmuSpec, 'other', 'DSB');

/** DSB's IC3, class MF: three cars sharing a bogie at each joint, their sides ribbed; the driving car and the middle car are drawn. */
export const classMF: ClassArt = { ...mf, articulated: true, gap: 0.2 };

const x31k = artFromSpec(specX31K as unknown as DmuSpec, 'other', 'SKANETRAFIKEN');

/** The Øresundståg's X31K: three cars each on its own bogies; the driving car and the middle car are drawn. */
export const classX31K: ClassArt = { ...x31k, gap: 0.2 };

const er = artFromSpec(specER as unknown as DmuSpec, 'other', 'DSB');

/** DSB's IR4, class ER: the IC3's electric sister, four cars; the driving car and the middle car behind it are drawn. */
export const classER: ClassArt = { ...er, articulated: true, gap: 0.2 };

/** DSB's Vectron, class EB, at the head of its double-deck coaches. */
export const classEB: ClassArt = artFromSpec(specEB as unknown as DmuSpec, 'loco', 'DSB');
const se = artFromSpec(specSE as unknown as DmuSpec, 'other', 'DSB');
// The builder makes a class's first two cars, so the third and fourth are each built as a second one.
const seCar = (car: unknown) => artFromSpec({ ...specSE, model: { ...specSE.model, next: car } } as unknown as DmuSpec, 'other', 'DSB').next;

/** DSB's S-tog class SE: the SA's four-car brother, with a cab car at each end. */
export const classSE: ClassArt = { ...se, more: [seCar(specSE.model.third), { ...seCar(specSE.model.rear), cabAt: 'rear' }], gap: 0.4, doorSeal: 0.04 };

/** Alstom's Coradia LINT 41: two diesel cars on a shared middle bogie, run by Denmark's local railways. */
export const classLINT41: ClassArt = { ...artFromSpec(specLINT41 as unknown as DmuSpec, 'other', 'LOKALTOG'), articulated: true, sharedWheelbase: specLINT41.model.sharedWheelbase };

/** Siemens's Desiro Classic, class MQ: two diesel cars on a shared middle bogie, Arriva's in Jutland and now DSB Vores Tog's. */
export const classMQ: ClassArt = { ...artFromSpec(specMQ as unknown as DmuSpec, 'other', 'DSB'), articulated: true, sharedWheelbase: specMQ.model.sharedWheelbase };

/** The IC2: the IC3's two-car sister from Randers, a cab at each end and the cars on a shared middle bogie, all Lokaltog's now. */
export const classIC2: ClassArt = { ...artFromSpec(specIC2 as unknown as DmuSpec, 'other', 'LOKALTOG'), articulated: true, sharedWheelbase: specIC2.model.sharedWheelbase };
