import type { ClassArt } from '../model/types';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import specSA from './SA/spec.json';
import specSE from './SE/spec.json';
import specLINT41 from './LINT41/spec.json';

// Denmark's trains, built from their measured specs (classes/<code>/spec.json)
// with the same builder as the diesels.

const sa = artFromSpec(specSA as unknown as DmuSpec, 'other', 'DSB');
// The train is eight cars (SA, SB, SC, SD and back again); four are drawn, which fills
// every view. The second (SB) carries the pantograph, and the next two are like it without.
const sc = { ...sa.next, roof: sa.next.roof?.filter((item) => item.kind !== 'pantograph') };

/** DSB's S-tog class SA: short cars 0.4 m apart, each axle a single one (`wheelbase` 0). */
export const classSA: ClassArt = { ...sa, more: [sc, sc], gap: 0.4, doorSeal: 0.04 };

const se = artFromSpec(specSE as unknown as DmuSpec, 'other', 'DSB');
// The builder makes a class's first two cars, so the third and fourth are each built as a second one.
const seCar = (car: unknown) => artFromSpec({ ...specSE, model: { ...specSE.model, next: car } } as unknown as DmuSpec, 'other', 'DSB').next;

/** DSB's S-tog class SE: the SA's four-car brother, with a cab car at each end. */
export const classSE: ClassArt = { ...se, more: [seCar(specSE.model.third), { ...seCar(specSE.model.rear), cabAt: 'rear' }], gap: 0.4, doorSeal: 0.04 };

/** Alstom's Coradia LINT 41: two diesel cars on a shared middle bogie, run by Denmark's local railways. */
export const classLINT41: ClassArt = { ...artFromSpec(specLINT41 as unknown as DmuSpec, 'other', 'LOKALTOG'), articulated: true, sharedWheelbase: specLINT41.model.sharedWheelbase };
