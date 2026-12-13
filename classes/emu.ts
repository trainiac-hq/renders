import type { ClassArt } from '../model/types';
import { artFromSpec, type DmuSpec } from './dmu-spec';
import spec139 from './139/spec.json';
import spec230 from './230/spec.json';
import spec333 from './333/spec.json';
import spec334 from './334/spec.json';
import spec385 from './385/spec.json';
import spec395 from './395/spec.json';
import spec398 from './398/spec.json';
import spec399 from './399/spec.json';
import spec458 from './458/spec.json';
import spec484 from './484/spec.json';
import spec777 from './777/spec.json';

// Electric units built from their measured specs (classes/<code>/spec.json)
// with the same builder as the diesels: the face in metres from its centre
// line, a livery per operator.

/** 139: the Stourbridge branch's Parry People Movers, one little car with the same cab at both ends. */
export const class139: ClassArt = { ...artFromSpec(spec139 as unknown as DmuSpec, 'other', 'LM'), single: true, gear: { bogie: 'inside-frame' } };

/** 333: Northern's Siemens units, a black screen mask over a yellow bumper. */
export const class333: ClassArt = artFromSpec(spec333 as unknown as DmuSpec, 'other', 'NT');

/** 334: ScotRail's Junipers, from two photographs solved together. */
export const class334: ClassArt = artFromSpec(spec334 as unknown as DmuSpec, 'other', 'SR');

/** 385: ScotRail's Hitachi units, from three photographs solved together as cameras. */
export const class385: ClassArt = artFromSpec(spec385 as unknown as DmuSpec, 'at200', 'SR');

/** 395: Southeastern's Javelins, from three photographs solved together; a long nose, so its front is laid over it. */
export const class395: ClassArt = artFromSpec(spec395 as unknown as DmuSpec, 'javelin', 'SE');

/** 458: South Western's 458/4s, from three photographs solved together with the rails. */
export const class458: ClassArt = artFromSpec(spec458 as unknown as DmuSpec, 'other', 'SW');

/** 484: Island Line's Vivarail units, Underground D78s rebuilt. */
export const class484: ClassArt = artFromSpec(spec484 as unknown as DmuSpec, 'other', 'IL');

/** 777: Merseyrail's Stadler METROs, from Stadler's own drawing; the cars share the bogie at the joint. */
export const class777: ClassArt = { ...artFromSpec(spec777 as unknown as DmuSpec, 'flirt', 'ME'), articulated: true };

const tramTrain = artFromSpec(spec398 as unknown as DmuSpec, 'flirt', 'AW');
/** 398: Transport for Wales's Stadler tram-trains, from Stadler's own drawing. Its cars are short: two of them don't fill a picture. */
export const class398: ClassArt = { ...tramTrain, more: [tramTrain.next] };
const supertram = artFromSpec(spec399 as unknown as DmuSpec, 'flirt', 'SJ');
/** The 399's far end car as far as it shows behind the middle one: the near end car's side turned round, its cab left off. */
const farEnd = artFromSpec({ ...spec399, model: { ...spec399.model, next: spec399.model.farEnd } } as unknown as DmuSpec, 'flirt', 'SJ').next;
/** 399: Sheffield's Citylink tram-trains, measured off photographs. Its cars are short, so the far end car shows too. */
export const class399: ClassArt = { ...supertram, more: [farEnd] };

/** 230: the District line's D78 bodies rebuilt, Transport for Wales's with two doors a side and Great Western's with four. */
export const class230: ClassArt = artFromSpec(spec230 as unknown as DmuSpec, 'other', 'AW');
