// The shape of a train, as data. Every length is in metres; a point is
// [x, y] with x back from the nose tip of the leading car and y up from the
// top of the rail. A third element of 1 marks a sharp corner: everything
// else is drawn as a smooth curve through the points.

import type { BogieShape } from './bogies';
import type { Gear } from './gear';

export type Pt = readonly [number, number] | readonly [number, number, 1];

export type Nose = {
  /** The front's silhouette, from under the nose up to where it meets the roof. */
  profile: Pt[];
  /** The windscreen as the side sees it, if it does. */
  windscreen?: Pt[];
  /** Other glass on the nose: a cab side window, a gangway door's. */
  glazing?: Pt[][];
  /**
   * The glazing above sits on the nose's curve by design (a long nose's
   * cab side window), so the bodyside check (pipeline/bodyside.ts) leaves it.
   */
  glazingOnNose?: boolean;
  /** Black or dark glazing around the windscreen, drawn under it. */
  surround?: Pt[];
  /** The yellow warning panel, as much of it as shows from the side. */
  panel?: Pt[];
  lights?: Pt[][];
  /**
   * The front face, for a flat or raked front whose character the side
   * view can't show: windscreens, gangway door, lamps. Points are [u, y],
   * u across the front from the far edge (0) to the near corner (1).
   */
  face?: Face;
  /** Height of the buffers, on a locomotive: they stand at x 0, ahead of the cab. */
  buffers?: number;
  /** Their heads, where they're rectangles and not the usual ovals: metres wide and high. */
  bufferHeads?: { width: number; height: number };
  /**
   * Where the coupler's head meets the face (x back from the tip, its
   * centre's height), where a class measures it; by default it sits under
   * the nose's foot, and a long nose has none showing.
   */
  coupler?: { x: number; y: number };
  /** Its head's centre's height, where it stands in a recess in the face and was measured: its face is then the face's. */
  couplerHeight?: number;
  /** Lines drawn on the nose: a gangway door, panel joints. */
  lines?: Pt[][];
};

/**
 * A wiper's arm as two rods of bent tube side by side, in place of `elbow` and `pantograph`, from `pivot`
 * to a six-sided head at `tip`: `bends`, where the straight lengths would meet; `radius`, the bend's; `spacing`,
 * between the rods; `r`, their own radius; `sleeve`, the radius and length of the fatter part at each one's foot;
 * `head`, how wide and high the block is; `hose`, a washer's, as three places on one arc. All in metres.
 */
export type Linkage<P> = { bends: P[]; radius: number; spacing: number; r: number; sleeve: readonly [number, number]; head: readonly [number, number]; hose?: readonly [P, P, P] };

export type Face = {
  /** How wide the face draws, in metres along the train. */
  depth: number;
  /** Lowest height the face shows from; the profile's first point if not given. */
  bottom?: number;
  /** The warning panel. */
  panel?: Pt[];
  /** More of it, where it's in several pieces: either side of a gangway, a strip over the screens. */
  panels?: Pt[][];
  /** Black parts: windscreen surrounds, bumpers, destination screens. */
  dark?: Pt[][];
  /** A gangway door, drawn over the dark parts in the panel's colour. */
  gangway?: Pt[];
  /** A gangway door set in the face: in a raised rubber surround (the default), or flush, only its seam showing. */
  gangwayMount?: 'surround' | 'flush';
  /** Openings cut back into a flat face (a coupler pocket between bumper blocks, a doorway), `depth` metres deep, dark inside unless they've a colour (`Part`'s). */
  pockets?: { outline: Pt[]; depth: number; color?: string; /** On a long nose, the skin runs right to its edge, with none of the body showing round it. */ flush?: boolean }[];
  /**
   * Blocks standing `depth` metres out ahead of the face: anticlimbers
   * (black rubber, with `ribs` raised ribs across them), or in another
   * `color` anything matt and proud, as a coupler drawn flat or a roof cap.
   */
  blocks?: { outline: Pt[]; depth: number; ribs?: number; /** Follows the face round, not flat. */ follow?: boolean; color?: string }[];
  /**
   * Openings cut back into the face ([u, y] outlines, as seen head-on), each
   * `depth` metres in from the surface: the recess under a cab's front that
   * the coupler stands in, between the skirts either side of it.
   */
  recesses?: { outline: Pt[]; depth: number }[];
  /**
   * A gangway that stands out ahead of the face: a dark frame round the
   * door (its outline, [u, y]) carried forward `depth` metres on bellows,
   * the door at its front, with vertical seams at `seams` (fractions
   * across the door), the frame in `color` (black rubber by default).
   * Without it the door is set in the face.
   */
  gangwayFrame?: {
    outline: Pt[];
    depth: number;
    seams?: number[];
    color?: string;
    /** The door painted another colour below a height (metres), as a yellow lower half under black. */
    lower?: { to: number; color: string };
    /** The bellows' colour, where it isn't the default grey rubber: black, say. */
    bellows?: string;
    /** Leaning back with a raked face: metres back per metre up, from its foot. Upright by default. */
    rake?: number;
    /** How far in from the frame's front the door is, where that's far enough to see: a Sprinter's is back at the face. */
    door?: number;
  };
  screens: Pt[][];
  /**
   * The edges of exposed panes, one round each screen it holds: the glass's face level with the front out to its edge,
   * black on its inside as far as the screen's outline, and a narrow square-edged gap (`grooveSize`) to the body round it.
   */
  screenPanes?: Pt[][];
  /** The gap round each of `screenPanes`, and each groove's width, where the class gives them. */
  paneGaps?: number[];
  grooveWidths?: number[];
  /** The panel gaps' walls and floor are this colour, unlit, not rubber. */
  gapColor?: string;
  /** Black printed on a laid-on screen's glass, inside its edge. */
  screenBands?: Pt[][];
  /**
   * On a long nose, whose screens are otherwise laid on as dark glass: how
   * many of the first `screens` are cut through the nose and glazed, so the
   * cab shows behind them. The rest (a marker lamp's window, say) stay laid on.
   */
  clearScreens?: number;
  lights?: Pt[][];
  /** Seams: a gangway door's outline, panel joints. */
  lines?: Pt[][];
  /** Closed outlines cut as fine grooves: the edge of a door set flush in the face. */
  grooves?: Pt[][];
  /**
   * A part of the face that stands ahead of it, with its own front: the
   * pillar an end door and the destination display are set in, between
   * windscreens that lean back. Its outline head-on, and how far back its
   * front is at heights, as [y, x], x from the nose tip. Screens and
   * grooves inside the outline are set in it.
   */
  pillar?: { outline: Pt[]; front: (readonly [number, number])[] };
  /**
   * A broad rise in the face about its centre line, in metres: the destination
   * panel. `sides` gives [y, how far out its crown is flat, where it has died
   * away]; its side hollows from one to the other. Below `door`'s top it leaves
   * `door`'s half-width clear: [half, top].
   */
  swell?: {
    /** In side view, the one straight line from the bend above the door to the panel's top edge, [y, x]. */
    face: readonly [readonly [number, number], readonly [number, number]];
    /** The curve from that edge back into the roof: its control point and its end. */
    top: readonly [readonly [number, number], readonly [number, number]];
    /** Below the bend it dies away, down to this height. */
    dies: number;
    /** Its top edge seen from ahead: how far its arc comes down by the sides, how much further at the corners, and over what width they round off. */
    arc: readonly [sag: number, corner: number, radius: number];
    /** How far either side of where the top meets the roof it's rounded over (m, measured along the train). */
    blend: number;
    sides: (readonly [y: number, crown: number, foot: number])[];
    door?: readonly [half: number, top: number];
  };
  /**
   * A moulding under the face on each side of the coupler, as the block its
   * plan makes: `plan` runs from its inner end round the corner to its back
   * on the side, [x back from the tip, z out from the centre line]. It
   * stands from `lo` up to its `lip`, and from there slopes in to meet the
   * face at `hi`; its foot is `tuck` further in on the side than its lip.
   * `ribs` are the bars across its front, between `inner` and `outer`: an
   * anticlimber.
   */
  valance?: {
    plan: (readonly [number, number])[];
    lo: number;
    lip: number;
    hi: number;
    tuck?: number;
    color: string;
    /** Its shape head-on, [z out from the centre line, y], where that isn't all of the block; `radius` rounds its corners. */
    outline?: (readonly [number, number])[];
    radius?: number;
    ribs?: { inner: number; outer: number; lo: number; hi: number; count: number; depth: number };
  };
  /**
   * Joints that run across the panel to its edge (a long nose's, laid on):
   * each end is carried on, or cut back, to exactly where the painted
   * panel ends (its outline, or a lamp recess cut through it) or to the
   * joint it points at.
   */
  edgeLines?: Pt[][];
  /**
   * On a long nose, the panel's sides run along the lamp recesses' inner
   * edges, from the panel's top down to this height (metres), meeting the
   * lamps' covers with no gap, then ease back to the panel's own outline.
   */
  panelToLamps?: number;
  // What only the rendered art shows:
  /** Perforated metal grilles: vents, horns. */
  grilles?: Pt[][];
  /** A plain disc this wide (radius, metres) in the middle of each grille, with no holes, where a badge is put on it. */
  grilleBoss?: number;
  /**
   * A long nose's grilles as painted plates, not bare metal: round holes in staggered rows, this far apart (metres), in bars of
   * this colour (a livery part by name, or a colour). By default they're fine bright mesh.
   */
  grilleHoles?: { pitch: number; bars: string };
  /** Grilles set straight into the paint, not into a dark panel, in a black frame this wide (metres): a small slot low on a nose. */
  grillesInPaint?: number;
  /** Lines of livery colour this wide (metres) along a path, as round a windscreen's top. */
  /**
   * The path the livery's line at the cantrail takes over a long nose, u
   * from 0 to 1: its colour and width are the livery's, and its ends are
   * set to meet the line along the bodysides exactly.
   */
  cantrailLine?: Pt[];
  /** Where the line stops and starts again, as at a corner between two panels' stripes. */
  cantrailBreaks?: Pt[];
  /**
   * Other painted areas: a colour, or a livery's part by name for the one it has ('under', 'doors').
   * `radius`: its sharp corners' rounding (metres), where the livery's usual
   * one would blunt a small shape. `wraps`: the shape carries on round the
   * corner as the side's paint (a bumper, a cheek colour); validation then
   * checks the side wears it there at the same height (pipeline/paint.ts,
   * corner paint). `over`: the shape is painted over the face's mask and
   * panel rather than hidden under them (a livery line across a black mask).
   */
  shapes?: { pts: Pt[]; color: string; radius?: number; wraps?: boolean; over?: boolean }[];
  /** Wipers as parked, pivot to tip; by default one up each screen's outer edge. The blade, where it doesn't lie along the arm; the arm's elbow, where it's bent on its way from the pivot to the tip; `pantograph` where it's two rods side by side; `heavy` makes the arm, boss and blade that many times as thick; `washer`, how far along its blade a washer's box sits; `hose`, the places [u, y] its washer hose lies over on its way from the boss to where it goes into the face. */
  wipers?: { pivot: readonly [number, number]; tip: readonly [number, number]; blade?: readonly [readonly [number, number], readonly [number, number]]; elbow?: readonly [number, number]; pantograph?: boolean; heavy?: number; washer?: number; hose?: (readonly [number, number])[]; linkage?: Linkage<readonly [number, number]> }[];
  /**
   * Marker lamps standing proud of the face or the dome over it, its middle at [u, y]: a round lens of radius r,
   * or an oblong one `lens` wide and high, in a housing `rim` wider (0.03 if not said) or as wide and high as
   * `housing`, standing `out` off the skin (0.045), black or of a livery colour.
   */
  /** Panels standing `depth` proud of the face, with holes where the pockets, grilles and screws inside them are: the black middle of an Aventra's front. */
  /** `lift`: it stands on a spacer that far off the face, set in from its edge, so a shadow lies under that. */
  raised?: { outline: Pt[]; depth: number; color?: string; lift?: number }[];
  /** Joints too fine to show as more than a line: round a panel let flush into the face. */
  hairlines?: Pt[][];
  /**
   * On a long nose, joints of their own width and depth (metres): the gaps between panels that come off. With `bead`,
   * a rounded edge of that colour standing on the skin along the path instead, `width` across, which catches the light.
   * `flank` carries the path on down the side of the nose, as [metres back from the tip, y], where head-on can't place
   * it, and `tail` brings it back onto the front. With no `pts`, it's all flank and on both sides.
   */
  gaps?: { pts: Pt[]; flank?: Pt[]; tail?: Pt[]; width: number; /** Its width half way along, where it's wider there. */ swell?: number; depth?: number; bead?: string }[];
  /** Bright metal strips laid on the face, `proud` metres out: the trim along an Aventra's bumper top. */
  trims?: { outline: Pt[]; proud: number }[];
  /** Polished strips `width` wide along a line on the face, `proud` metres out: they mirror what's round them. */
  bands?: { line: Pt[]; width: number; proud: number }[];
  /** Small unlit lamps, each behind a round window `r` across in the face's glass: its emitters ([across, up, r] from the middle), and a silver dish `plate` across where it has one, `deep` behind. */
  lenses?: { at: readonly [number, number]; r: number; deep: number; plate?: number; /** Its bowl is dark glass, not silvered. */ dim?: boolean; leds: (readonly [number, number, number])[] }[];
  /** A flat satin band round each lamp cluster, laid on the face `proud` of it: `width` wide, inside the housing as drawn. */
  lampBand?: { width: number; proud: number };
  /** Rounded edges standing `rise` proud round a plate laid on the face, `width` wide, outside its outline. */
  lips?: { outline: Pt[]; width: number; rise: number; color: string }[];
  /** Screw heads on the face, domed, `r` across (default 0.012). */
  screws?: { at: readonly [number, number]; r?: number; color?: string; /** Lying flat on the skin, not pointing ahead. */ flat?: boolean; /** A flat one with the dark recess a bit goes in. */ socket?: boolean }[];
  roofLamps?: { at: readonly [number, number]; r: number; lens?: readonly [number, number]; rim?: number; housing?: readonly [number, number]; out?: number; color?: string; /** A housing with square sides and rounded corners, not round. */ square?: boolean }[];
  /** Grab handles across the face, from end to end as [u, y], each on a post at its ends standing `out` metres off the face (0.06 if not said). */
  handles?: { from: readonly [number, number]; to: readonly [number, number]; out?: number }[];
  /**
   * A unit number: its text, the middle of it as [u, y], and its height;
   * white unless `color` says otherwise, and on both sides with `both`.
   */
  number?: { text: string; at: readonly [number, number]; height: number; /** A hex, or one after `matte:` for vinyl that doesn't shine. */ color?: string; both?: boolean; weight?: 'regular' | 'light' | 'bold'; /** How far apart its figures stand, as a share of the font's own spacing (1). */ spacing?: number };
  /**
   * The panel stands this proud of the body (metres), a moulding of its
   * own: the nose cone of a Hitachi, say.
   */
  rise?: number;
  /** The lamp housing's wall: polished (the default) or black, as a moulded bezel is. */
  lampRim?: 'chrome' | 'black';
  /** Leans each lamp to lie along the skin instead of facing ahead: only where photos show the lamps themselves lean, as a raked front alone is no reason. */
  lampRake?: boolean;
  /**
   * How the lamps are set: in a deep recess with reflector bowls (the
   * default), or flush, under one clear cover following the surface, the
   * lamps just behind it: a headlamp reflector and a round LED cluster.
   * Glazed: the same cover as clear glass over a deep dark recess, in a
   * thin raised lip of body colour, the lamps seen behind it as they are:
   * a honeycomb LED cluster with its emitters, a chrome headlamp reflector.
   */
  lampStyle?: 'recessed' | 'flush' | 'glazed';
  /** A recessed or glazed housing's back painted this colour (the panel's yellow behind a clear cover, a pale grey behind a glazed one), or 'black' for smooth black plastic, where dark paint looks grainy; by default bare metal, or dark when glazed. */
  lampBack?: string;
  /** With the glazed style: the tail lamp's LEDs behind a red lens of its own (unlit it reads red), rather than a pale LED board. */
  glazedTail?: 'red';
  /** How dirty a clear windscreen is, 1 as most are and 0 wiped clean. */
  glassDirt?: number;
  /** Its clear glass is true, so what it mirrors doesn't swim. */
  glassFlat?: boolean;
  /** A windscreen laid on rather than cut is one dark surface of this colour (a hex). */
  screenTint?: string;
  /** The `grooves` are gaps between panels, not rubber seals: their walls are the paint of the front round them. */
  panelGaps?: boolean;
  /** What a clear windscreen shows beyond the cab's desk and seat: boxes [x0, x1, y0, y1, z0, z1] placed as a fitting's, z across from one side to the other. */
  cabin?: readonly (
    | ({ box: readonly [number, number, number, number, number, number]; color: string; bevel?: number } & PerView)
    /** A board of square dots facing ahead, as one thing: cells are [column, row] from z0 (across, going down as columns go on) and h0 (up, going down). */
    | ({ dots: { x: number; z0: number; h0: number; pitch: number; size: number; cells: readonly (readonly [number, number])[] }; color: string } & PerView)
  )[];
  /** How far a clear windscreen sits behind the skin (m), where it isn't the usual. */
  screenDepth?: number;
  /** A recess in each side of the face (`outline`, seen from ahead, mirrored). Its floor is the glass's own curve (Form.sweep); a station's section where the outline passes `at`, blended to the next, puts the sharp edge
   * on the skin `w` out from the outline, and runs straight from it to the floor `red` in from the edge, both as seen from ahead.
   * Above `paneFoot` the floor is the pane, a `gap` wide, `gapDepth` deep channel round it; below, it's `grey`. `band` is the black
   * printed on the pane's inside, `width` wide (`foot` along its bottom); what's inside it is seen dimly through (`color`, `glow`).
   * Between `corner`'s `from`, along the top, and `to`, down the inner
   * side, the edge instead turns up in one curve (`lead` of it straight, m)
   * into the side at `apex`. */
  recess?: {
    outline: (readonly [number, number])[];
    stations: { at: readonly [number, number]; w: number; red: number }[];
    corner?: { from: readonly [number, number]; to: readonly [number, number]; apex: readonly [number, number]; lead: number };
    gap: number;
    gapDepth: number;
    paneFoot: number;
    paneRadius: number;
    paint: { red: string; grey: string };
    /** How far the floor may stand ahead of the sharp edge (m), where it isn't the usual 2 mm. */
    proud?: number;
    band?: { width: number; foot?: number; color: string; glow: number };
  };
  /** The face grooves' width and depth (m), where they aren't the usual 12 mm square. */
  grooveSize?: readonly [number, number];
  /** With the glazed style: the tail lamp's LEDs in two rings round a dark middle on a dark board, lit one by one rather than the whole board glowing (717023), not a honeycomb. */
  ledPattern?: 'rings' | 'fine';
  /** Each glazed lamp behind a frosted lens of its own, all alike when off. */
  glazedLens?: 'frosted';
  /** How much of the usual glow a lit head lamp has round it, where it's dimmer than most in photos (1 by default). */
  lampGlow?: number;
  /** The headlamps' light where it isn't white. */
  lampColour?: string;
  /** The windscreen's glass where it isn't the side windows'. */
  screenColour?: string;
  /** The tail lamp unlit: a red lens (the default), a clear diffuser over LEDs, or a cluster of red LEDs ('led'). */
  tailLens?: 'red' | 'clear' | 'led';
  /** Head lamps lit low, with no glow round them, where photos show them dim. */
  lampDim?: boolean;
  /** The tail lamps lit red on the leading cab too, as BART's are in every photo of one coming in. */
  tailLit?: boolean;
  /** How rough the windscreen is, so what it reflects is spread soft; left out, a mirror. */
  screenRoughness?: number;
  /** How much of the usual the windscreen mirrors, where photos show it dark with little of the sky in it (1 by default). */
  screenMirror?: number;
  /** How much of the usual the windscreen lets through, where photos show it near black (1 by default). */
  screenThrough?: number;
  /**
   * The headlamp behind a lens of its own: `frosted` reads pale and even when it's off (the 345's frosted lenses'
   * look, materials.lens_off); `clear` is clear glass over a bright, finely faceted reflector, as a Pendolino's is;
   * `silver` is a bright polished bowl in a chrome bezel; `barred` is a round module of bright
   * bars under rows of emitters, on silver (S Stock's).
   * By default it's a bare chrome bowl with its bulb; `ringed` is a ribbed ring round a dark
   * middle with a small faceted lens at its centre.
   */
  headLens?: 'frosted' | 'clear' | 'domed' | 'ringed' | 'silver' | 'barred' | 'bowl';
  /** How far, at most, a lamp's hole is cut outside its drawn housing; 12 mm unless said. */
  lampMargin?: number;
  /** false: a glazed lamp's glass meets the body with no raised lip or joint round it. A colour: a raised lip painted so round the housing, whatever the lamp's style. */
  lampLip?: boolean | string;
  /** How wide that lip is, where it isn't the usual 14 mm; `lampLip: 'body'` paints it as the front round it. */
  lampLipWidth?: number;
  /** The cab's walls and ceiling seen through the windscreen: pale grey (#B4B4B0) unless this says otherwise. */
  cabLining?: string;
  /**
   * Which way a cluster puts its headlamp: towards the corner (the default)
   * or the centre line; in an upright housing, on top (the default) or,
   * with 'below', under the tail lamp.
   */
  headlamps?: 'outboard' | 'inboard' | 'below';
  /**
   * The lamps in each housing of `lights`, where measured: each a round
   * lamp at [u, y] head-on, of radius r (metres). Either one list per
   * housing (in the order of `lights`), or one flat list whose lamps go in
   * whichever housing holds their centre. A housing with none gets the
   * largest pair that fits. A marker is a small white lamp beside the
   * headlamp, seen unlit as an LED cluster.
   */
  lampUnits?: LampSpot[][] | LampSpot[];
};

/** A measured lamp on a face: [u, y] head-on, radius r (metres). */
/** `deep`: metres in from the skin the lamp stands, where that's further than its housing would put it. */
/** `lit`: burning as the train is run, whatever TRAIN_HEADLAMPS says. */
export type LampSpot = {
  kind: 'head' | 'tail' | 'marker';
  at: readonly [number, number];
  r: number;
  lit?: boolean;
  deep?: number;
  /** A small lamp in a reflector box: how far from it the box's straight edge is, towards the middle of its housing. */
  dish?: number;
  /** A square lamp `2r` a side, and its lens's colour unlit. */
  square?: boolean;
  color?: string;
  /** A lamp on an upright face in a box of its own, behind a pane on a roof's slope: the housing goes straight back, and its emitters are the full-sized honeycomb. */
  box?: boolean;
};

export type Door = {
  /** Centre of the opening. */
  x: number;
  w: number;
  leaves?: 1 | 2;
  /** The driver's door: narrower, never in a contrasting colour. */
  cab?: boolean;
  /**
   * The hand rails either side of a cab door: steel ones standing off the
   * body (the default on a locomotive and on stock glazed in gaskets), dark
   * upright slots let into it, or none (the default on anything newer).
   */
  rails?: 'proud' | 'recessed' | 'none';
  /** Window in the leaf, low and high, when it differs from the bodyside's. */
  window?: readonly [number, number];
  /** The leaf has no window. */
  blind?: boolean;
  /**
   * Where a leaf's window runs across it, as distances from the door's
   * centre line towards the front (mirrored on a pair of leaves; on a
   * single leaf, negative is behind the centre); the whole leaf by default.
   */
  panes?: readonly [number, number];
  /** Bottom and top of the leaf in metres above the rail, when measured. */
  span?: readonly [number, number];
  /** Corner radius of the leaf's windows when `panes` gives them, if not the bodyside's (a stadium window's is half its width). */
  paneRadius?: number;
  /** How far into the car a hung leaf on the doors' own section reaches, where the usual would show inside a cab. */
  back?: number;
  /** Its panes are bonded on, level with its face, this wide in black round their edges. */
  paneBorder?: number;
  /**
   * How far the leaves' outer faces stand out from the bodyside (metres),
   * where they hang on its outside and slide along it, as on most Tube
   * trains: modelled as leaves of their own. Set in the side by default.
   */
  hung?: number;
  /**
   * How far in from the bodyside the leaves' faces are (metres), where they
   * slide into pockets in it: modelled as an opening with the leaves at its
   * back.
   */
  set?: number;
  /** Corner radius of a hung leaf, or of a set-in one's opening (0.03 m unless measured). */
  leafRadius?: number;
  /** Black rubber on a hung leaf: how wide down its trailing edge (a single leaf's rear, `leading` its front), and where a pair meets (a set-in pair too). */
  rubber?: {
    trailing?: number;
    meeting?: number;
    leading?: number;
    color?: string;
    /** The body's cut round the leaves is the rubber's colour too, where photos show them dark grey rather than black. */
    flush?: boolean;
  };
  /** How much wider than a hung pair the body is cut, clear of the leaves' paint (m). */
  margin?: number;
  /** A push button on each leaf of a hung door: how far from the door's centre line, its height above the rail and its radius. */
  button?: { from: number; y: number; r: number };
};

/**
 * Evenly spaced windows between two points; a count of 0 is one continuous
 * ribbon. Heights, low and high, where these differ from the car's: a
 * double-decker's upper deck.
 */
export type Windows = readonly [from: number, to: number, count: number, heights?: readonly [number, number]];

export type RoofItem =
  /** `raised`: how far above the roof its head stands, at the wire; it's folded down unless that's said. `tram`: up, it's a tram's, a stout post and a frame widening to the head. */
  | { kind: 'pantograph'; x: number; raised?: number; tram?: boolean }
  /** `x` is its front edge; `h` how far it stands above the roof's line (0.17 m unless measured). */
  | { kind: 'pod' | 'exhaust' | 'dome'; x: number; w: number; h?: number }
  /** A casing along the middle of the roof, `h` over its crown, with rows of slots low on its sides and grilles flush with its top, each [from, to] along the car. */
  | { kind: 'cover'; x: number; w: number; h: number; slots?: (readonly [number, number])[]; grilles?: (readonly [number, number])[]; /** How far its long top edges are rounded over. */ round?: number; /** Joints between lengths of it, at these places. */ seams?: number[]; /** Its half section instead of a box: [out from the centre line, above the roof under it], from the middle out to its foot. */ profile?: (readonly [number, number])[] }
  /** A plate lying on the roof's curve, from `z[0]` to `z[1]` out from the centre line (or between the heights `y`, on its shoulder), `h` thick; on both sides unless `near`. */
  /** `laid`: a sheet lying on the body as it's built, right across it, to these half-widths at its front and back: a cover over a dome. */
  | { kind: 'plate'; x: number; w: number; z?: readonly [number, number]; y?: readonly [number, number]; h: number; color?: string; near?: boolean; laid?: readonly [number, number] }
  /** A box there, its top `h` above the crown (below it, where `h` is less than nothing), its ends leaning in by `lean`, or each by its own (`ends`). */
  | { kind: 'block'; x: number; w: number; z: readonly [number, number]; h: number; color?: string; near?: boolean; lean?: number; ends?: readonly [number, number] }
  /** A round one (a ventilator, an aerial's foot), `w` across, `z` out from the centre line on the near side, its top `h` above the roof beneath it; `ribbed`, an insulator. */
  | { kind: 'drum'; x: number; w: number; z: number; h: number; color?: string; ribbed?: boolean }
  /** A cable along the train, `w` long, `h` above the crown. */
  | { kind: 'wire'; x: number; w: number; z: number; h: number };

/**
 * A fitting modelled on its own, placed in metres on its car: x back from
 * the car's front, y up from the rail, z out from the centre line. On both
 * sides unless `sides` says otherwise; `across` runs a box from one side to
 * the other. Its colour is a hex, one after `matte:` for paint that doesn't shine (a roof's), one after `satin:` for rubber with a soft
 * shine (a window's seal), one after `cab:` for something dull inside a cab
 * (a blind), `glow:<hex>:<strength>` for one that's lit, or a material: 'under', 'black', 'rubber', 'metal',
 * 'bright' (polished), 'steel' (stainless), 'glass', 'pane' (a side window's), 'clear' (glass one sees
 * through), 'body'.
 */
/** For what a train carries in one photo and not another: the only render views it's in, or those it's left out of. */
export type PerView = { views?: string[]; notViews?: string[] };

export type Part = {
  color: string;
  sides?: 'both' | 'near' | 'far' | 'across';
  /** Its x is measured from the skin of the cab's front instead (negative stands proud), so it follows the face: a wiper, a grab handle. */
  onFace?: boolean;
  /** Hung off the body: its x measured from the front's skin where it stands, or (a disc) its distance across from the side's. */
  on?: 'face' | 'side';
} & PerView & (
  | { box: readonly [x0: number, x1: number, y0: number, y1: number, z0: number, z1: number]; bevel?: number }
  /** A rail or pipe of radius r along points, its bends rounded. */
  | { rod: (readonly [x: number, y: number, z: number])[]; r: number; /** A closed rod along a side as a window's seal: inside, it comes down to the glass `reach` in, `rise` above its line. */ lip?: readonly [reach: number, rise: number]; /** A closed rod on the front or a side as a flat plate instead, `r` to each side of its line and this proud. */ band?: number }
  /**
   * A solid with this outline all along one axis: [z, y] along the car ('x'),
   * [x, z] upwards ('y') or [x, y] across ('z'), from and to on that axis;
   * `radius` rounds its corners.
   */
  | { prism: (readonly [number, number])[]; axis: 'x' | 'y' | 'z'; from: number; to: number; radius?: number; bevel?: number }
  /** A skin through cross-sections of as many points each, one after the other: a thin curved plate, smooth along its length. */
  | { loft: (readonly [x: number, y: number, z: number])[][] }
  /** The solid stretched round these points: a fairing whose every face leans. */
  | { hull: (readonly [x: number, y: number, z: number])[]; bevel?: number }
  /** A panel lying on the car's skin, `out` proud of it: its outline [x, y] as the side sees it, every level crossing it twice; `radius` rounds its corners. */
  | { sheet: (readonly [number, number])[]; out: number; radius?: number }
  /** A round boss: its centre, radius and thickness, facing sideways or forwards. */
  | { disc: readonly [x: number, y: number, z: number]; r: number; depth: number; faces: 'side' | 'front' }
  /** Lettering standing on a side where the body's own can't reach (a number on a fitting): where its middle is, `z` out from the centre line, and how high its capitals are. */
  | { text: string; at: readonly [x: number, y: number, z: number]; height: number; /** Of the typeface's own width (1), where the figures are condensed. */ width?: number; sides?: 'both' | 'near' | 'far' }
);

/**
 * One thing hung under the floor, as measured on photographs: `x` is its
 * front, back from its car's, `foot` and `top` are up from the rail (`top`
 * the bodyside's lower edge where it isn't said), `in` how far inside the
 * bodyside its face stands. What its face is: doors (`case`, as many as
 * `doors` says, 0 for one plain face), level slats (`louvres`), upright fins,
 * a grille in a frame (`mesh`); or no case at all: a cylinder along the car
 * (`tank`, `silencer`) or across it (`drum`), an engine on its raft, a beam
 * with nothing behind it (`rail`), a panel at the side (`panel`), or the
 * panels that hide it all (`skirt`), with their joints, their groups of slats
 * (`vents`) and their wire meshes (`mesh`), each [from, to, foot, top].
 */
export type Hung = {
  kind: 'case' | 'louvres' | 'fins' | 'mesh' | 'tank' | 'drum' | 'engine' | 'silencer' | 'rail' | 'panel' | 'skirt';
  x: number;
  w: number;
  foot: number;
  top?: number;
  in?: number;
  /** A hex, or a livery's part by name; the underframe's own unless it says. */
  color?: string;
  doors?: number;
  /** How much of its lower outer edge is cut back, and how much further in its face stands at its foot than at its top. */
  chamfer?: number;
  lean?: number;
  /** A skirt that leans in as a curve, steeper towards its foot. */
  curved?: boolean;
  joints?: number[];
  vents?: (readonly [number, number, number, number])[];
  mesh?: (readonly [number, number, number, number])[];
  /** Notches along a skirt's foot that its catches sit in. */
  notches?: { at: number[]; w: number; h: number; color: string };
  /** What it is, for whoever reads the spec. */
  what?: string;
};

export type Car = {
  /** Its creases are shaded crisply, as a faceted front's are. */
  crisp?: boolean;
  /**
   * Folds the car's shell is shaded sharp along, however shallow: heights on
   * the section, and the centre line up to `centre`. With `only`, nothing else
   * of the shell is sharp, whatever its angle.
   */
  folds?: { y?: number[]; centre?: number; only?: boolean };
  /**
   * Flat faces sliced off the car's shell, hard round their edges: each the
   * plane through three points [x from the car's front, y, z across], what's
   * beyond it from the car's middle taken away. `both`: its mirror image on the
   * other side too. See CONTRIBUTING.md.
   */
  cuts?: { through: [readonly [number, number, number], readonly [number, number, number], readonly [number, number, number]]; both?: boolean }[];
  /**
   * Openings sunk into a side, dark inside, such as a vent's between its slats: the outline [x, y] as the side sees
   * it, every level crossing it twice, and how deep it goes at its foot and its top, which slopes its floor.
   */
  pockets?: { outline: (readonly [number, number])[]; depth: readonly [foot: number, top: number]; sides?: 'both' | 'near' | 'far'; /** Its inside's paint; black unless it says. */ color?: string }[];
  /** A cab's own side windows, glazed as the rest are, on one side only where `sides` says: [from, to] along the car, [foot, top] and their corners' radius. */
  cabWindows?: { along: readonly [number, number]; heights: readonly [number, number]; radius: number; sides?: 'both' | 'near' | 'far'; /** Bonded on, all but level with the side, this wide in black round its edge. */ border?: number }[];
  /** The height above which `crown` draws the section down; a little under the cantrail otherwise. */
  crownFrom?: number;
  length: number;
  /** How wide this car is, where it's narrower than `Form.width`: it's built as wide as the rest, then drawn in across, its bogies aside. */
  width?: number;
  /** How far behind the car ahead it is, where that isn't as far as the others are (`ClassArt.gap`). */
  gap?: number;
  /** A cab of its own, the leading car's again: at its front where it leads another tram coupled behind the first, or turned round at its rear. */
  cabAt?: 'front' | 'rear';
  /** Fine gaps between the sides' panels, [x, foot, top]: cut into the car's own paint, so their shade comes from the light. */
  slots?: (readonly [number, number, number])[];
  /** What's cut away of it, right across: round its bogies, under its cab. The outline of each as the side sees it, its corners rounded by `radius`; `within`, only so far out from the centre line; `along`, its outline is as the front sees it, [z out from the centre line, y], on each side, from one place along the car to another; the colour of the cut, a hex, a livery's part by name (its underframe's unless it says), or `body` for whatever's painted there. */
  cutaways?: { outline: (readonly [number, number])[]; radius?: number; within?: number; along?: readonly [number, number]; color?: string }[];
  doors: Door[];
  windows: Windows[];
  /** Window heights, when this car's differ from the class's: a loco's coach. */
  window?: readonly [number, number];
  /** Bogie centres. */
  bogies: number[];
  /** Its bogies carry current collector shoes over an outside rail (the `underground` bogie). */
  shoegear?: boolean;
  /** Its wheels and bogies where they aren't the leading car's: the coach behind a locomotive. */
  running?: { wheel?: number; wheelbase?: number; bogie?: string; shape?: BogieShape };
  roof?: RoofItem[];
  /**
   * Windows that open at the top: the bar between the fixed pane and the
   * hopper over it, [from, to] along the car, `at` its height. `split`: the
   * hopper is two side by side, a bar between them.
   */
  hoppers?: { at: number; windows: (readonly [number, number])[]; split?: boolean };
  /** Small things on its sides, as measured: the amber lamps that light while a door is open, plates and marks bright enough to see, and panels that show only by their outline (a window plated over). `x` from the car's front, all at their centres; `what` names each for whoever reads the spec. */
  fittings?: { kind: 'lamp' | 'label' | 'outline'; x: number; y: number; w: number; h: number; color?: string; what?: string; round?: boolean }[];
  /** The buttons by its passenger doors: a row of them, or several rows at different heights. */
  buttons?: Buttons | readonly Buttons[];
  /** Upright hand rails on its sides, as measured: where along, how high each runs, how wide it is and how far out it stands, its colour (a hex or a livery's part by name), and how wide the dark slot is that it's let into, if it is. A cab door's `rails` are then 'none'. */
  handrails?: { x: number; span: readonly [number, number]; w: number; out: number; color: string; slot?: number }[];
  /** A black rubber joint down its side, foot to cantrail, over whatever it's painted: from and to along it. */
  seal?: readonly [number, number];
  /** The panels between its bogies, on a class that has them (ClassGear.skirts): where their joints are and their grilles, [from, to, foot, top], and the notches along their foot that their catches sit in. Without it there's a joint every 1.75 m and a grille in every third panel. */
  skirt?: { joints: number[]; vents: (readonly [number, number, number, number])[]; foot?: number; notches?: { at: number[]; w: number; h: number; color: string } };
  /** Equipment wells, [from, to]: the roof drops to `heights.well` there, easing down over half a metre either side. */
  wells?: (readonly [number, number])[];
  /** The roof's height along the car where it rises and falls along its length (a nose's hump, a casing that is one skin with the roof): a smooth line through [x, y], from its front to its end. It takes the place of `wells`. */
  crown?: readonly (readonly [number, number])[];
  /** A fine groove cut right across the roof in one plane, where two parts of the shell meet: `x` from the nose's tip, `half` how far out it runs each side. */
  crownJoint?: { x: number; width: number; depth: number; half: number };
  /** Soft convex edges in the shell of its cab, on both sides: along each `line`, one Bézier curve whose control points are [x from the nose's tip, height, how far it stands out], the skin swells to it from `reach` away, rounded over `soft`. `then`: further curves that carry the same line on. `sunk`: the line is instead the upper and front edge of a panel under it, leaning in from nothing there to `depth` ([x, metres in] at two places, even between them) `reach` below it, and coming out again on a slant over the last `back` along. */
  corners?: { line: (readonly [number, number, number])[]; then?: (readonly [number, number, number])[][]; reach: number; soft: number; sunk?: { depth: readonly [readonly [number, number], readonly [number, number]]; back: number } }[];
  /**
   * Rounded housings standing out of both sides (a door camera's, say): the
   * middle of each, how long, high and far out, and its colour, a hex or a
   * livery's part by name.
   */
  blisters?: { x: number; y: number; w: number; h: number; out: number; color: string }[];
  /** Where the sides are carried lower between the bogies (a low floor): down to `foot`, in a hex or a livery's part by name. */
  sills?: { from: number; to: number; foot: number; color: string }[];
  /** Underframe equipment boxes, from and to. */
  under?: (readonly [number, number])[];
  /** Cases under the floor that stand out, as measured, beside whatever `under` draws: where each starts, how long and deep it is, and its colour if it isn't the underframe's. */
  cases?: { x: number; w: number; h: number; color?: string }[];
  /** All that hangs under its floor, thing by thing as measured: `under` and `cases` aren't drawn then. */
  hung?: Hung[];
  /** Nothing is seen below its sides. */
  bare?: boolean;
  /** Nothing lies behind what hangs under it: one sees through. */
  open?: boolean;
  /** A loco or power car with no passenger windows: louvres instead. */
  louvres?: (readonly [number, number])[];
  /** Named groups of parts built as written, after the fittings, and drawn again alone by --quick (pipeline/blender/components.py). */
  components?: Readonly<Record<string, readonly Part[]>>;
  /** Fittings of its own: steps, rails, sole bars, equipment cases where measured. */
  parts?: Part[];
};

/** Which car: the leading one, the next, or one behind by its place in the train (2 is the third). */
export type CarName = 'cab' | 'next' | number;

export type Heights = {
  /** Bottom edge of the bodyside skirt. */
  bottom: number;
  /** Where the bodyside turns into the roof. */
  cantrail: number;
  roof: number;
  /** The roof over the cars' equipment wells (`Car.wells`), lower than `roof`. */
  well?: number;
  /** Bodyside windows, bottom and top. */
  window: readonly [number, number];
};

export type ClassArt = {
  /** Livery family: the operator's livery for this kind of train. */
  family: Family;
  /** ATOC codes of the operators running the class now (see FLEET.md). */
  operators?: string[];
  /**
   * Operators that ran the class and no longer do, with the last day (or
   * month) in passenger service: still rendered, for journeys logged then,
   * but not current. See FLEET.md for the sources.
   */
  historical?: Record<string, string>;
  /** Drawn with stand-in art until it's measured and built (CONTRIBUTING.md). */
  needsArt?: true;
  /**
   * What differs where an operator runs another sub-class of it (a 150/1
   * with no gangway among 150/2s, say): merged over the class's own data
   * for that operator's render only.
   */
  byOperator?: Record<string, Partial<Omit<ClassArt, 'byOperator' | 'operators' | 'historical'>>>;
  nose: Nose;
  heights: Heights;
  /** Thin joints or creases that run along the bodysides from end to end, broken by the doors: their heights. */
  joints?: readonly number[];
  /** Where the sides or the roof are pressed into ribs along the car, as stainless steel is: between which heights, how far apart the ribs are, how deep, whether they run on over the doors, and how far they stop short of the leading car's front and of every other end. */
  flutes?: { lo: number; hi: number; pitch: number; depth?: number; doors?: boolean; short?: readonly [front: number, others: number] }[];
  /**
   * What closes the gap between the cars, where it isn't black bellows: a
   * smooth panel a little inside the sides (with the black `notice` some
   * have), a moulding the car behind carries forward to within `gap` metres
   * of the car ahead, or bellows of another colour, `half` as wide as the
   * body, between the heights in `span`, that stop `clear` metres short of
   * a locomotive ahead. Bellows have cables slung beside them unless `cables`
   * is false. `color` is a hex, a livery's part by name, or for a
   * moulding 'paint': the car's own paint goes on across it.
   */
  closure?: { kind: 'panel' | 'moulding' | 'bellows'; color: string; gap?: number; notice?: boolean; half?: number; span?: readonly [number, number]; clear?: number; cables?: boolean };
  /**
   * A facet on the car ends' sides that leans in towards the joint between
   * the cars: over how long, and how far it is in from the widest of the
   * side at the very end (metres). A `corner` is in by that much at every
   * height; one with a `top` only below it, from nothing there to all of it
   * at the foot.
   */
  ends?: { from: number; in: number; corner?: boolean; top?: number };
  /** Black rubber round every passenger door, where it's wide enough to see: how wide (metres). */
  doorSeal?: number;
  /** Ribs that run along the roof: their heights, and where the first car's start (behind its cab's dome). */
  ribs?: { at: readonly number[]; from: number };
  wheel: number;
  wheelbase: number;
  /** How high the floor over the bogies is, where the sides come down past it (`Car.cutaways`). */
  floor?: number;
  /** The leading car, nose included. */
  cab: Car;
  /** The car behind it, of which only the front shows. */
  next: Car;
  /** The cars behind that, where cars are short enough to show them (a tram's sections): each as far behind the last as `next` is behind `cab`. */
  more?: Car[];
  /** Two cars sharing a bogie at the joint, as on a FLIRT. */
  articulated?: boolean;
  /** Wheelbase of the bogie two articulated cars share, where it isn't the end bogies'. */
  sharedWheelbase?: number;
  /** A railcar that runs alone: its rear is its front turned round, and no car follows it. */
  single?: boolean;
  /** Corner radius of the bodyside windows (0.12 m unless measured). */
  windowRadius?: number;
  /** Corner radius at the rear of the cab car and both ends of the next. */
  endRadius?: number;
  /** Between one car's body and the next's, in metres (0.7 unless measured). */
  gap?: number;
  /**
   * What shows between two cars: bellows of the body's own section set in
   * by `inset`, from `lo` up to `hi` (metres), their top corners rounded
   * over from `shoulder`, in this colour; or 'none' where the cars have no
   * gangway between them. Black rubber bellows three quarters as wide as
   * the body by default.
   */
  between?: 'none' | { inset: number; lo: number; hi: number; shoulder: number; color?: string; pitch?: number; depth?: number };
  /** How strong the fine specks of road dirt are on the paint, 1 as on most trains and 0 none. */
  roadSpecks?: number;
  /** Hex colours for what's otherwise drawn black, where a train's isn't: the seals of its doors, side windows and windscreen, the blocks and recess lips on its front, and a lamp cluster's joint line and housing. */
  blackParts?: { seal?: string; block?: string; lampJoint?: string; lampHousing?: string };
  /**
   * How much of the train the hero view frames, in metres back from the
   * nose, where that isn't the leading car and five metres more: short
   * cars framed on 25 m are drawn at the scale of a train of 20 m cars.
   */
  heroReach?: number;
  /** How far the passenger doors stand in from the side (metres); the shared table `DOORS` fills this by class. */
  doorRecess?: number;
  /** What the rendered art needs that a side view can't say. */
  form?: Form;
  /** Its seats stand along its sides (model/saloon.ts fills this by class), so that none show through its windows: only the poles down its middle, yellow ones or of steel. */
  along?: 'yellow' | 'steel';
  /** Bogie and coupler types (model/gear.ts); the shared table `GEAR` fills this by class. */
  gear?: Gear;
  /** A snowplough under the front, measured per class (off unless given). */
  plough?: Plough;
};

/**
 * A snowplough: a V of steel plate under the leading end, its point ahead
 * of the face, seen head-on `halfWidth` either side of the centre line from
 * `bottom` to `top` metres above the rail. `ahead` is how far its point leads
 * the face, `sides` how far its outer ends do; `rake` how far the foot leads
 * the top. Colour: a livery field (`panel`, `under`, ...) or a hex.
 */
export type Plough = { top: number; bottom: number; halfWidth: number; ahead: number; sides: number; rake?: number; color?: string };

/**
 * The train in three dimensions, for the rendered art. The side view gives
 * the nose's centre line; this gives its plan and the body's section.
 */
export type Form = {
  /** Over the bodysides at the waist. */
  width: number;
  /** How far each bodyside leans in between the waist and the cantrail. */
  tumblehome: number;
  /** How far in the sides stand at heights below the waist, where they curve under, as [y, metres]; the last entry 0. */
  tuck?: (readonly [number, number])[];
  /** How far in the sides of the nose come at heights near its foot, as [y, metres], the last entry 0; and how far back they're out to the car's own again. */
  foot?: { in: (readonly [number, number])[]; to: number };
  /** A nose reaching below the skirt's foot takes its section there by a stretch with no corner in it, not a straight one. */
  easedFoot?: boolean;
  /** The roof across, cantrail to crown: 2 (the default) an ellipse; higher, flatter on top with tighter shoulders. */
  roofSquareness?: number;
  /**
   * The body's section where `width`, `tumblehome` and an elliptical roof
   * can't give it (a Tube car, round all the way up from the waist): half
   * of it as a curve of [half width, height] from the skirt's foot up to
   * the crown on the centre line, each higher than the one before. It
   * replaces the other three; `width` should be its widest.
   */
  section?: Pt[];
  /**
   * The cab's own section, where its moulding stands out from the rest of
   * the car (level with doors hung outside it, say): drawn as `section` is,
   * and how far back from the nose tip it runs.
   */
  mask?: {
    section: Pt[];
    to: number;
    /** Its section at its rear edge, where it widens towards it. */
    rear?: Pt[];
    /** `rear` is reached by `to`, not only where the face's lowest corners end: for a joint there that shows its shape. */
    rearByTo?: boolean;
  };
  /**
   * The outer faces of doors hung outside the body, where they don't stand
   * the same way out from it all the way up (a Tube car's shoulder): half of
   * their section as `section` is drawn, from below the doors' feet to above
   * their heads.
   */
  leaf?: Pt[];
  /** The moulding round a car's plain ends, where it stands out from the car's section: its own, and how far along the car it runs. */
  rim?: { section: Pt[]; length: number };
  /**
   * The nose in plan: how far behind its centre line the sides of the front
   * stand, at heights, as [y, metres]. A flat front stands a corner's
   * radius back; a long nose tapers by metres.
   */
  setback: (readonly [number, number])[];
  /** The plan between centre line and sides: 2 is round, more is a flatter front with tighter corners. One for the whole nose, or by height as [y, squareness]: a flat face under a round dome. */
  squareness: number | (readonly [number, number])[];
  /**
   * Windscreens swept round from the door pillar: `edge` is their red edge as
   * one line up the side, `out` metres from the centre line by height and
   * `line.back` metres behind the nose tip at height `line.at`, coming forward
   * either way by [k, p] as k times the distance to the power p; `under` is its
   * lower run as [metres out, height], below which the red is one surface down
   * to the nose as drawn at the skirt, and `depth` is how far back part of that
   * run stands, [metres out, x], its ends on the surface. The side's curve
   * (`plan`) is read so that the skin stands on it.
   *
   * `glass` is the pane's own curve, convex both ways and taken from neither
   * the nose nor the edge (x back from the nose tip). By the door it stands at
   * `foot.door` up to `foot.y`, then leans back as the `bend` power of the
   * height, passing `top.door` at `top.y`; outward from `from` it falls back as
   * the `power` of the distance, through `foot.outer`, [metres out, x].
   */
  sweep?: {
    glass: { from: number; foot: { y: number; door: number; outer: readonly [number, number] }; top: { y: number; door: number }; bend: number; power: number };
    edge: { line: { back: number; at: number; below: [number, number]; above: [number, number] }; out: (readonly [number, number])[]; under: (readonly [number, number])[]; depth: (readonly [number, number])[]; as: number };
  };
  /** How far out from the centre line a pointed plan (squareness under 2) is rounded off, as a fraction of the half-width: without it the front has a crease down its middle. */
  centre?: number;
  /**
   * The plan drawn, where it isn't `squareness`'s curve (a front of flat
   * panels): how much of `setback` the front stands back, 0 to 1, at each
   * fraction out from the centre line, as [fraction, setback].
   */
  plan?: Pt[];
  /** Plans at heights, where the front isn't as broad low down as it is higher up: the one at any height is between those drawn above and below it. */
  plans?: { y: number; plan: Pt[] }[];
  /** How far the front is drawn forward off its plan, the weight at a height times the distance (m) out from the middle. */
  flatten?: { height: (readonly [number, number])[]; across: (readonly [number, number])[] };
  /**
   * A front of flat faces meeting at creases, stood on or let into its
   * profile. Each crease runs out from the middle as [z, height, x], the
   * creases from the lowest up; x is where the profile's x would be. `edge`
   * is how far across the faces reach, [height, z], and `round` the radius
   * their creases and sides are eased over. `tab` is a raised middle piece,
   * with its own x by height and half its width, [height, z]. `crisp: false`
   * leaves the car to the usual shading rule, for one whose sharp edges are
   * marked (Car.folds).
   */
  facets?: { creases: (readonly (readonly [number, number, number])[])[]; edge: (readonly [number, number])[]; round: number; tab?: { x: (readonly [number, number])[]; half: (readonly [number, number])[] }; crisp?: false };
  /**
   * Thin joints in a nose's skin, drawn as seen from the side: lines of
   * [x from the tip, height], `width` across, on what's further out than
   * `across`. Each stretch is cut flat through the skin.
   */
  joints?: { width: number; color: string; lines: { at: (readonly [number, number])[]; across: number }[] };
  /**
   * A roof sunk between the two shoulders of the section, which stand above it
   * as rails: `profile` is [across, height] from the floor's edge, up the rail's
   * inner side, to where the section's own roof carries on.
   */
  roofWell?: { profile: (readonly [number, number])[]; floor: string };
  /**
   * The front's middle set back between its sides (a panel between two
   * bumpers): how deep and how far out from the centre line, by height, as
   * [y, metres], with walls `ease` metres wide. `cut`: the walls are too
   * steep for the shell's mesh to follow, so it's cut into the shell.
   */
  hollow?: { depth: (readonly [number, number])[]; half: (readonly [number, number])[]; ease: number; cut?: boolean; /** Twice the rings across the front, so that the step keeps to an edge that curves. */ fine?: boolean; /** Its floor, however deep, takes the face's paint and shapes, not the side's. */ painted?: boolean };
  /**
   * How the glass is set: in rubber gaskets, recessed, as on older stock,
   * or bonded flush with a black border, as on most built since the 1990s.
   */
  glazing?: 'gasket' | 'bonded';
  /** How far behind the side the windows' glass sits (metres), where it isn't as `glazing` has it: nearly nothing for glass all but level with its seal. */
  paneDepth?: number;
  /** The saloon's glass is clear, with a simple inside behind it (floor, seats, poles, the far side's windows), not a picture of one painted on the glass. */
  clearSaloon?: boolean;
  /** Its sides are long aluminium extrusions running the car's length, not sheets on frames: what they mirror runs straight along them, with only long gentle waves. */
  extruded?: boolean;
  /**
   * Its painted panels stand this far off flat (m) over half a metre or so, with lesser ripples at shorter lengths, and
   * the gloss over them is uneven too: what's mirrored in the paint breaks up. Lettering, glass and underframe don't.
   */
  uneven?: number;
  /** How much of the slow waves and ripples every side has its paint shows, 1 unless said. */
  sheetWaves?: number;
  /**
   * Its separate panels, so each has its own unevenness, changing at the joint round it: outlines in metres seen head-on,
   * [out from the centre line, y], or from the side, [back from the tip, y]. Later ones lie over earlier ones.
   */
  unevenPanels?: { front?: Pt[]; side?: Pt[] }[];
  /** Windows set in metal frames (aluminium, say) instead of rubber: the frame's colour and how wide it shows (metres). */
  frame?: { color: string; width: number };
  /**
   * A long nose's features seen head-on, u across the body at each height.
   * The rendered art lays them over the nose's surface; a flat front gives
   * its features in the nose's face instead.
   */
  front?: Face;
  /** A long nose's flanks as the side sees them, carrying on from `front` behind the nose. */
  side?: {
    panel?: Pt[];
    dark?: Pt[][];
    /** Lamp clusters running along the flank, headlamp forward. */
    lights?: Pt[][];
    /**
     * The lamps in each flank cluster, where measured: each a round lamp
     * at [x, y] in the same side view, of radius r (metres). Otherwise
     * the largest pair that fits is chosen.
     */
    lampUnits?: { kind: 'head' | 'tail' | 'marker'; at: readonly [number, number]; r: number; lit?: boolean; dish?: number; square?: boolean; color?: string }[];
    /** Panel joints: an access hatch's outline. */
    lines?: Pt[][];
    /** Joints that stop at their ends rather than closing on themselves. */
    seams?: Pt[][];
    /** A black frame this wide round the nose's own windows, in place of the usual broader one. */
    windowFrame?: number;
    /** The nose's own windows as one tinted surface of this colour (a hex), where there's no cab to see behind them. */
    windowTint?: string;
    /** Glazing bars across the nose's own windows. */
    bars?: Pt[][];
  };
  /**
   * The valance under the front, where the nose comes down below the skirt:
   * how far back from the tip it runs, and over how long it rises to the
   * skirt there. By default a flat front's is short with a steep rear edge
   * and a long nose's sweeps up to the first wheel.
   */
  chin?: { to: number; ramp: number; /** Its lower edge as [x, height] in place of the even rise, where something else is fitted up to it. */ line?: (readonly [number, number])[]; /** The front stays one rounded surface down to its foot, as a deep-cornered face does: the floor isn't drawn in under it, which creases a rounded nose. */ deep?: boolean };
  /** The cab end is a rubber moulding this far back from the tip: satin, with no clear coat to mirror the studio. */
  moulding?: number;
  /**
   * An aerial dome on the nose's top, this far back from the tip; or `at` that far back, `r` across (0.09 if not
   * said), and with `lamp` a marker lamp's grey lens in it, as on a Pendolino's dome.
   */
  antenna?: number | { at: number; r?: number; lamp?: boolean };
};

export type Family =
  | 'hst'
  | 'loco'
  | 'iet'
  | 'pendolino'
  | 'voyager'
  | 'sprinter'
  | 'turbostar'
  | 'networker'
  | 'electrostar'
  | 'desiro'
  | 'desiro-city'
  | 'aventra'
  | 'civity'
  | 'flirt'
  | 'javelin'
  | 'at200'
  | 'arterio'
  | 'kiss'
  | 'tube'
  | 'other';

/**
 * A stripe along the bodyside. lo and hi are fractions of the side, from
 * the bottom of the skirt (0) to the cantrail (1). from and to limit it
 * along the leading car, in metres from the nose tip.
 */
export type Band = {
  lo: number;
  hi: number;
  color: string;
  from?: number;
  to?: number;
  /** Lean the band's front end back by this much at its top edge. */
  slant?: number;
  /** Only on the leading car, only on those behind, or only on one of them. */
  car?: CarName;
};

/** A free shape on the leading car: x in metres from the nose tip, y a fraction of the side. */
export type Swoosh = {
  points: Pt[];
  color: string;
  /** On a car behind, x from its front end. */
  car?: CarName;
  /** Fill the shape with dots of this radius instead of solid colour. */
  dots?: number;
  /**
   * A graded dot field instead (ScotRail's saltire): dots on a staggered
   * grid `pitch` metres apart along the car and `rowPitch` up, their radius
   * going from `from` at the shape's front (smallest x) to `to` at its rear;
   * alternate rows offset by half a pitch unless `stagger` is false.
   */
  dotFade?: { pitch: number; rowPitch: number; from: number; to: number; stagger?: boolean };
  /** Separate discs instead of the outline filled: the middle of each, in the outline's units, and its radius in metres. */
  discs?: (readonly [number, number, number])[];
  /**
   * Painted under the window band, as a cab end's colour is; or over the door
   * leaves too ('doors'), where the livery runs across their tops; by default
   * over the band and under the doors.
   */
  layer?: 'under' | 'doors';
  /** Corner radius for its sharp points (metres), when a livery's usual rounding would blunt small shapes. */
  radius?: number;
};

/**
 * A stripe on every passenger door leaf: `from` and `to` across it as
 * distances from the door's centre line (mirrored on a pair of leaves),
 * `lo` and `hi` in metres above the rail.
 */
/** Buttons by each passenger door: how far from its centre (towards the rear is positive), on the leaves (as far in as they stand) or on the side; `round` ones are a ring with a dark face. */
export type Buttons = { dx: number[]; y: number; w: number; h: number; color: string; on: 'leaf' | 'side'; round?: boolean };

export type DoorStripe = {
  from: number;
  to: number;
  lo: number;
  hi: number;
  color: string;
  /** Teeth over it, a sawtooth: triangles of this colour with their bases on the `from` edge, `pitch` metres apart, the second leaf's half a pitch on (the 345's yellow and black). */
  teeth?: { pitch: number; color: string };
};

export type Livery = {
  body: string;
  roof: string;
  /** A car of bare stainless steel: wherever its paint is one of these colours, there's none, and the steel shows, as light or dark as the colour is. */
  steel?: readonly string[];
  /** How rough its clear coat is, where that isn't the usual 0.03: a fleet that is washed and polished often mirrors more sharply. */
  coat?: number;
  /** Paint of the `roof` colour has no clear coat and mirrors next to nothing, as a weathered grey roof doesn't. */
  roofMatt?: boolean;
  /** The black round its side windows doesn't shine. */
  frameMatt?: boolean;
  /** How much clear coat what's black on a nose has, 0 to 1, where black glass mirrors the sky too hard. */
  blackCoat?: number;
  /** The colour of the brake dust over its running gear, where it isn't the usual grey brown: rust brown on a fleet whose discs shed it. */
  brakeDust?: string;
  /** How many pale spots dried rain has left on its nose, 0 to 1, as a photo shows them. */
  spots?: number;
  bands?: Band[];
  swooshes?: Swoosh[];
  /** A dark band around the bodyside windows, whatever their height on the class. */
  windowBand?: string;
  /**
   * Black glazing from door to door: each bay's windows in one ribbon of
   * this colour, over the livery's shapes, stopping short of the doors.
   */
  ribbon?: string;
  /** How far the ribbon stands above and below the glass, and its corners' radius, where they're not the usual. */
  ribbonEdge?: { margin: number; radius: number };
  /** Where the window band starts on the leading car, when not just ahead of the first window. */
  windowBandFrom?: number;
  /** Door leaves, when they differ from the bodyside. */
  doors?: string;
  /** Stripes on the door leaves, over the leaves' colour. */
  doorStripes?: DoorStripe[];
  /** The warning panel; most fronts are yellow. 'none' leaves the front in its livery. */
  panel?: string;
  /** The front gangway door, when it isn't the warning panel's colour. */
  gangway?: string;
  /** The front face, when it isn't the bodyside colour. */
  face?: string;
  /** The windscreen surround. */
  surround?: string;
  /** Above the cantrail at the cab, ahead of where the roof's paint starts, when not the body's colour. */
  dome?: string;
  /** How far down a long nose's crown is the dome's colour, where that isn't just its top. */
  domeFrom?: number;
  /** The valance under the front (below the bodyside's foot), when not the body's colour. */
  chin?: string;
  /** Underframe and bogies. */
  under?: string;
  /** Sides carried lower between the bogies (`Car.sills`), where they name it. */
  sill?: string;
  /** Roof equipment (pods, domes), when it isn't the roof's colour. */
  roofKit?: string;
  /** The coupler head's colour where this livery's isn't the class's (model/gear.ts `couplerColour`). */
  coupler?: string;
  glass?: string;
  /** How bright the saloon's windows are, what shows through them and what they reflect: 1, or less for near-black glass. */
  saloon?: number;
  /** How strongly the saloon's windows mirror the sky and the ground, the upper deck's most: none unless it says, 1 as a bright day. */
  mirror?: number;
  /**
   * Marks on the bodyside: a logo or wordmark as SVG content in its own
   * viewBox, fitted into a box in metres (x along the car, y up from the
   * rail), on the leading car unless `car` says otherwise.
   */
  marks?: { svg: string; viewBox: readonly [number, number]; x: readonly [number, number]; y: readonly [number, number]; car?: CarName }[];
  /** What the car behind wears where it differs: a locomotive's coaches. */
  coach?: Partial<Livery>;
  /** Logos and wordmarks on the train, as the real one carries them (pipeline/branding.ts). */
  branding?: Branding[];
  /** The unit's number where its sides carry it. */
  numbers?: Lettering[];
  /** The face's number as this operator's unit carries it, where the class's face has one: the same unit as `numbers`. */
  frontNumber?: string;
};

/**
 * Plain lettering on a car's side or the nose's flank, placed as `Branding`
 * is: a unit number, set in the renderer's own typeface.
 */
export type Lettering = {
  text: string;
  on?: 'side' | 'flank';
  car?: 'cab' | 'next';
  at: readonly [number, number];
  /** Of the figures, in metres. */
  height: number;
  color: string;
  /** How far the figures lean: 0.2 for a slope of one in five. */
  slant?: number;
  sides?: 'both' | 'near' | 'far';
};

/**
 * A logo or wordmark laid on the train: vector artwork from `logos/`,
 * placed and sized by measured numbers (a class's spec.json), modelled in
 * Blender from the SVG's own curves so it stays sharp at any size.
 */
export type Branding = PerView & {
  /** The artwork: a file in logos/, without `.svg` (`GW`, `GW-wordmark`). */
  logo: string;
  /**
   * On a car's bodyside (the default), on a passenger door's leaf (placed as
   * on a side), on the front, or on the nose's flank: placed as on a side
   * ([x, y] on its car) but laid onto the curved nose ahead of the
   * flat bodyside, each point dropped onto it from the side.
   */
  on?: 'side' | 'door' | 'front' | 'flank';
  /** On the side, which car: the leading one by default. */
  car?: CarName;
  /**
   * The artwork's centre: on a side, [x back from that car's front, y up]
   * in metres; on the front, [u across the face 0..1, y up].
   */
  at: readonly [number, number];
  /** On the front: a sticker, lying on what it's on and casting no shadow. */
  flat?: boolean;
  /** Its height in metres, upright as the artwork is drawn (before `rotate`). Its width follows: nobody's logo is stretched. */
  height: number;
  /** Turned this many degrees anticlockwise as seen: 90 for lettering reading upwards. */
  rotate?: number;
  /** Every filled shape in this one colour; otherwise the artwork's own colours. */
  color?: string;
  /** On a side: both sides (the default), or only the near (the one the hero view sees) or the far. */
  sides?: 'both' | 'near' | 'far';
  /**
   * On the far side the artwork reads the right way round (the default),
   * as lettering does; 'mirrored' where the real train carries a mirror
   * image there (an emblem facing the direction of travel on each side).
   */
  far?: 'reads' | 'mirrored';
  /** On a side, a label on the glass of a window: how far in from the bodyside the glass is. */
  glass?: number;
  /** On a sign of its own (`Car.parts`) and not the side: how far out from the centre line the sign's face is. */
  sign?: number;
  /** On the front, how far behind what's there it stands: a destination display in the cab, behind the windscreen's glass. */
  behind?: number;
};
