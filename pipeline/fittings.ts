import { colourOf } from './colour';
import type { Bodyside } from './layout';
import type { Buttons, Car, Livery } from '../model/types';

/** A small thing on the train's sides: its centre along the train and up, and how far in from the side it stands (on a door that does). */
export type Fitting = { kind: 'lamp' | 'label' | 'button'; x: number; y: number; w: number; h: number; inset: number; color: string; round?: boolean };

const AMBER = '#C9761B';

export function fittings(livery: Livery, cars: readonly (readonly [Car, number])[], side: Bodyside): Fitting[] {
  return cars.flatMap(([car, x0]) => [
    ...(car.fittings ?? []).flatMap((f): Fitting[] => {
      if (f.kind === 'outline') return [];
      // What's on a door stands as far in as it does.
      const door = side.doors.find((d) => Math.abs(x0 + f.x - d.x) < d.w / 2 && f.y > d.lo && f.y < d.hi);
      return [{ ...f, kind: f.kind, x: x0 + f.x, inset: door?.recess ?? 0, color: colourOf(livery, f.color ?? AMBER) }];
    }),
    ...(car.buttons === undefined ? [] : Array.isArray(car.buttons) ? car.buttons : [car.buttons]).flatMap((b: Buttons) =>
      side.doors
        .filter((d) => !d.cab && d.x >= x0 && d.x <= x0 + car.length)
        .flatMap((d) => b.dx.map((dx): Fitting => ({ kind: 'button', x: d.x + dx, y: b.y, w: b.w, h: b.h, inset: b.on === 'leaf' ? d.recess : 0, color: colourOf(livery, b.color), ...(b.round ? { round: true } : {}) }))),
    ),
  ]);
}
