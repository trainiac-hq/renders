/**
 * Whether Transport for London's marks (the roundel, car numbers and line
 * names in its lettering) are on the trains, as the other operators' are.
 * They are its trademarks: every one is placed through `marks`, so this is
 * the one switch.
 */
export const TFL_MARKS = true;

/** Marks of Transport for London's a livery carries: none when they're off. */
export const marks = <T>(placed: T[]): T[] => (TFL_MARKS ? placed : []);
