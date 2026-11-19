// Configuration du baromètre pour les scripts Node : même source que scripts/parc.py.
// scripts/ecrans_en_ligne.csv déclare les sites ; config/parc.json (facultatif, ou BAROMETRE_CONFIG) les précise.
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const RACINE = fileURLToPath(new URL('..', import.meta.url)); // se termine par « / », supporte les espaces
const chemin = process.env.BAROMETRE_CONFIG || `${RACINE}config/parc.json`;
export const CFG = existsSync(chemin) ? JSON.parse(readFileSync(chemin, 'utf8')) : {};
export const ROBOT = CFG.robot?.nom || 'Opquast-barometre';
const CONTACT = CFG.robot?.contact || '';

/** En-tête User-Agent des scripts qui s'annoncent comme robot. */
export const agentUtilisateur = (version, role) => `${ROBOT}/${version} (${role}, lecture seule${CONTACT ? '; ' + CONTACT : ''})`;

/** Plateforme d'un site : « shopify » ou « autre » (sources propres à Shopify sautées). */
export const plateforme = nom => ((CFG.sites || {})[nom]?.plateforme || CFG.plateforme_par_defaut || 'autre').toLowerCase();
