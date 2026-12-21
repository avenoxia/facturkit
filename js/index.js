'use strict';
// facturkit-js — détection du format et contrôles de cohérence arithmétique (EN 16931) de factures CII et UBL, sans dépendance.
// Contrôle partiel : les schémas et schematrons officiels sont appliqués par le noyau Python ou l'API (validerViaApi).

function parse(xml) {
  if (/<!DOCTYPE/i.test(xml)) throw new Error('DOCTYPE interdit');
  const root = { name: '#doc', children: [], attrs: {}, text: '' };
  const stack = [root];
  const re = /<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<!\[CDATA\[([\s\S]*?)\]\]>|<(\/?)([A-Za-z_][\w.:-]*)((?:\s+[\w.:-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>|([^<]+)/g;
  let m;
  while ((m = re.exec(xml))) {
    const top = stack[stack.length - 1];
    if (m[1] !== undefined) { top.text += m[1]; continue; }
    if (m[6] !== undefined) { top.text += decode(m[6]); continue; }
    if (!m[3]) continue;
    if (m[2] === '/') {
      const el = stack.pop();
      if (local(el.name) !== local(m[3])) throw new Error('XML mal formé : </' + m[3] + '>');
      continue;
    }
    const attrs = {};
    m[4].replace(/([\w.:-]+)\s*=\s*("([^"]*)"|'([^']*)')/g, (_, k, __, a, b) => { attrs[k] = decode(a !== undefined ? a : b); });
    const el = { name: m[3], attrs, children: [], text: '' };
    top.children.push(el);
    if (!m[5]) stack.push(el);
  }
  if (stack.length !== 1 || root.children.length !== 1) throw new Error('XML mal formé');
  return root.children[0];
}
function decode(s) {
  return s.replace(/&(lt|gt|amp|quot|apos|#\d+|#x[0-9a-f]+);/gi, (_, e) => ({ lt: '<', gt: '>', amp: '&', quot: '"', apos: "'" }[e] ||
    String.fromCodePoint(e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10))));
}
const local = (n) => n.split(':').pop();
const kids = (el, name) => el ? el.children.filter((c) => local(c.name) === name) : [];
const kid = (el, ...path) => path.reduce((e, n) => (e ? kids(e, n)[0] : undefined), el);
const txt = (el, ...path) => { const e = kid(el, ...path); return e ? e.text.trim() : undefined; };
function desc(el, name, out = []) { for (const c of el.children) { if (local(c.name) === name) out.push(c); desc(c, name, out); } return out; }

// Montants en dix-millièmes (BigInt) : pas d'erreur d'arrondi binaire.
function amt(s) {
  if (s === undefined || s === '') return null;
  const m = /^\s*(-?)(\d*)(?:\.(\d*))?\s*$/.exec(s);
  if (!m) return null;
  const frac = ((m[3] || '') + '0000').slice(0, 4);
  const v = BigInt((m[2] || '0') + frac);
  return m[1] ? -v : v;
}
const TOL = 100n; // 0,01
const fmt = (v) => (Number(v) / 10000).toFixed(2);
const abs = (v) => (v < 0n ? -v : v);

const XR = 'urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0';
const BIS = 'urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0';

function detecter(xml) {
  const r = typeof xml === 'string' ? parse(xml) : xml;
  const n = local(r.name);
  if (n === 'CrossIndustryInvoice') {
    const g = txt(r, 'ExchangedDocumentContext', 'GuidelineSpecifiedDocumentContextParameter', 'ID') || '';
    const fx = /urn:factur-x\.eu:1p0:(minimum|basicwl|basic|en16931|extended)/.exec(g);
    if (fx) return { syntaxe: 'CII', profil: fx[1], identifiant: g };
    if (g.includes('xeinkauf.de:kosit:xrechnung')) return { syntaxe: 'CII', profil: 'xrechnung', identifiant: g };
    return { syntaxe: 'CII', profil: g.startsWith('urn:cen.eu:en16931:2017') ? 'en16931' : 'inconnu', identifiant: g };
  }
  if (n === 'Invoice' || n === 'CreditNote') {
    const c = txt(r, 'CustomizationID') || '';
    const profil = c === XR || c.startsWith(XR + '#') ? 'xrechnung' : c === BIS ? 'peppol-bis' : c.startsWith('urn:cen.eu:en16931:2017') ? 'en16931' : 'inconnu';
    return { syntaxe: 'UBL', profil, identifiant: c };
  }
  if (n === 'CrossIndustryDocument') return { syntaxe: 'ZUGFeRD1', profil: 'non pris en charge', identifiant: '' };
  return { syntaxe: 'inconnue', profil: 'inconnu', identifiant: '' };
}

function constat(code, champ, message, attendu, declare) { return { code, gravite: 'erreur', champ, message, attendu: fmt(attendu), declare: fmt(declare) }; }

function controlerCII(r) {
  const out = [];
  const tr = kid(r, 'SupplyChainTradeTransaction');
  const sett = kid(tr, 'ApplicableHeaderTradeSettlement');
  const sum = kid(sett, 'SpecifiedTradeSettlementHeaderMonetarySummation');
  if (!sum) return out;
  const devise = txt(sett, 'InvoiceCurrencyCode');
  const declLignes = amt(txt(sum, 'LineTotalAmount'));
  let s = 0n, n = 0;
  for (const li of kids(tr, 'IncludedSupplyChainTradeLineItem')) {
    if (txt(li, 'AssociatedDocumentLineDocument', 'ParentLineID')) continue; // sous-ligne EXTENDED : comptée dans sa ligne parente
    const v = amt(txt(li, 'SpecifiedLineTradeSettlement', 'SpecifiedTradeSettlementLineMonetarySummation', 'LineTotalAmount'));
    if (v === null) return out; s += v; n++;
  }
  if (n && declLignes !== null && abs(s - declLignes) > TOL) out.push(constat('JS-BT106', 'BT-106', 'Somme des lignes différente du total des lignes', s, declLignes));
  const tva = kids(sett, 'ApplicableTradeTax').map((t) => amt(txt(t, 'CalculatedAmount')));
  const tvaDecl = kids(sum, 'TaxTotalAmount').filter((t) => !t.attrs.currencyID || t.attrs.currencyID === devise).map((t) => amt(t.text.trim()))[0];
  if (tva.length && !tva.includes(null) && tvaDecl != null) {
    const st = tva.reduce((a, b) => a + b, 0n);
    if (abs(st - tvaDecl) > TOL) out.push(constat('JS-BT110', 'BT-110', 'Total TVA différent de la somme de la ventilation', st, tvaDecl));
  }
  const base = amt(txt(sum, 'TaxBasisTotalAmount')), ttc = amt(txt(sum, 'GrandTotalAmount'));
  if (base !== null && ttc !== null && tvaDecl != null && abs(base + tvaDecl - ttc) > TOL) out.push(constat('JS-BT112', 'BT-112', 'Total TTC différent de HT + TVA', base + tvaDecl, ttc));
  return out;
}

function controlerUBL(r) {
  const out = [];
  const tot = kid(r, 'LegalMonetaryTotal');
  if (!tot) return out;
  const devise = txt(r, 'DocumentCurrencyCode');
  const lignes = kids(r, 'InvoiceLine').concat(kids(r, 'CreditNoteLine'));
  const vals = lignes.map((l) => amt(txt(l, 'LineExtensionAmount')));
  const decl = amt(txt(tot, 'LineExtensionAmount'));
  if (vals.length && !vals.includes(null) && decl !== null) {
    const s = vals.reduce((a, b) => a + b, 0n);
    if (abs(s - decl) > TOL) out.push(constat('JS-BT106', 'BT-106', 'Somme des lignes différente du total des lignes', s, decl));
  }
  const taxe = kids(r, 'TaxTotal').map((t) => kid(t, 'TaxAmount')).filter((t) => t && (!t.attrs.currencyID || t.attrs.currencyID === devise))[0];
  const ht = amt(txt(tot, 'TaxExclusiveAmount')), ttc = amt(txt(tot, 'TaxInclusiveAmount'));
  if (taxe && ht !== null && ttc !== null) {
    const t = amt(taxe.text.trim());
    if (abs(ht + t - ttc) > TOL) out.push(constat('JS-BT112', 'BT-112', 'Total TTC différent de HT + TVA', ht + t, ttc));
  }
  return out;
}

function controler(xml) {
  const r = parse(xml);
  const d = detecter(r);
  const constats = d.syntaxe === 'CII' ? controlerCII(r) : d.syntaxe === 'UBL' ? controlerUBL(r) : [];
  return { ...d, constats, portee: 'cohérence arithmétique seulement ; validation complète : noyau Python ou API' };
}

async function validerViaApi(url, octets, { cle, langue = 'fr', fetchImpl = globalThis.fetch } = {}) {
  const r = await fetchImpl(url.replace(/\/$/, '') + '/valider?langue=' + encodeURIComponent(langue), {
    method: 'POST', body: octets, headers: { 'Content-Type': 'application/octet-stream', ...(cle ? { Authorization: 'Bearer ' + cle } : {}) },
  });
  if (!r.ok) throw new Error('API : HTTP ' + r.status);
  return r.json();
}

module.exports = { parse, detecter, controler, validerViaApi, amt };
