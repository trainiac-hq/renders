/**
 * How far in from the side a class's passenger doors stand when shut, in
 * metres: doors that slide into pockets or over the inside of the skin are
 * behind it, and their openings show a shadow along the top and the front
 * edge. A class not in the table has plug doors, flush with the side.
 * Read off photographs against the doors' own height.
 */
export const DOORS: Record<string, number> = {
  '150': 0.09,
  '153': 0.04,
  '155': 0.04,
  '156': 0.04,
  '318': 0.05,
  '319': 0.05,
  '320': 0.05,
  '323': 0.045,
  '455': 0.05,
  '456': 0.05,
  '465': 0.03,
  '466': 0.03,
  '507': 0.05,
  '508': 0.05,
  '769': 0.05,
  '800': 0.08,
  '801': 0.08,
  '802': 0.08,
  '803': 0.08,
  '805': 0.08,
  '807': 0.08,
  '810': 0.08,
  '700': 0.09,
  '707': 0.09,
  '717': 0.09,
  '385': 0.04,
  '395': 0.03,
};
