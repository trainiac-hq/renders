/**
 * Classes whose seats stand along their sides, backs to the windows: from
 * outside one sees clean across the train over them, but for the poles people
 * hold. Everyone else's stand across it, and their backs show over the
 * windows' sills.
 */
const YELLOW_POLES = ['345', '378', '484', '710', '1972', '1973', '1992', '1992WC', '1995', '1996', '2009', '2024', 'S7', 'B23', 'LRV4', '1400', '1900'];
const STEEL_POLES = ['R46', 'R62', 'R62A', 'R68', 'R142', 'R142A', 'R143', 'R160', 'R179', 'R188', 'R211', 'R211S', '0700', '1700', '1800', 'CALIFORNIA', 'POWELLHYDE', 'POWELLMASON'];

export const ALONG: ReadonlyMap<string, 'yellow' | 'steel'> = new Map([...YELLOW_POLES.map((code) => [code, 'yellow'] as const), ...STEEL_POLES.map((code) => [code, 'steel'] as const)]);
