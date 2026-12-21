'use strict';
// Tests facturkit-js (node:test). Corpus extraits par tests/run.sh dans $L2_CORPUS : ferd/*.xml (CII officiels), xr/*.xml (KoSIT), pp/*.xml (OpenPeppol).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const fk = require('..');

const C = process.env.L2_CORPUS;
const lire = (d) => fs.readdirSync(path.join(C, d)).filter((f) => f.endsWith('.xml')).sort().map((f) => [f, fs.readFileSync(path.join(C, d, f), 'utf8')]);

for (const [f, x] of lire('ferd')) {
  test('FeRD officiel sans incohérence : ' + f, () => {
    const r = fk.controler(x);
    assert.strictEqual(r.syntaxe, 'CII');
    assert.deepStrictEqual(r.constats, []);
  });
}
for (const [f, x] of lire('xr')) {
  test('XRechnung KoSIT : ' + f, () => {
    const r = fk.controler(x);
    assert.strictEqual(r.profil, 'xrechnung');
    assert.deepStrictEqual(r.constats, []);
  });
}
for (const [f, x] of lire('pp')) {
  test('Peppol officiel : ' + f, () => {
    const r = fk.controler(x);
    assert.strictEqual(r.profil, 'peppol-bis');
    assert.deepStrictEqual(r.constats, []);
  });
}

const x02 = lire('ferd').find(([f]) => f.startsWith('X02_01'))[1];
test('sous-lignes EXTENDED : total des lignes altéré détecté', () => {
  const r = fk.controler(x02.replace('<ram:LineTotalAmount>1405.00</ram:LineTotalAmount>', '<ram:LineTotalAmount>1505.00</ram:LineTotalAmount>'));
  assert.deepStrictEqual(r.constats.map((c) => c.code), ['JS-BT106']);
  assert.strictEqual(r.constats[0].attendu, '1405.00');
});
test('CII : total TTC altéré détecté', () => {
  const r = fk.controler(x02.replace('<ram:GrandTotalAmount>1671.95</ram:GrandTotalAmount>', '<ram:GrandTotalAmount>1671.00</ram:GrandTotalAmount>'));
  assert.ok(r.constats.some((c) => c.code === 'JS-BT112'));
});
const pp = lire('pp')[0][1];
test('UBL : total HT des lignes altéré détecté', () => {
  const m = /(<cac:LegalMonetaryTotal>[\s\S]*?<cbc:LineExtensionAmount[^>]*>)([\d.]+)/.exec(pp);
  const r = fk.controler(pp.replace(m[0], m[1] + (Number(m[2]) + 10).toFixed(2)));
  assert.ok(r.constats.some((c) => c.code === 'JS-BT106'));
});
test('montants exacts sans arrondi binaire', () => { assert.strictEqual(fk.amt('0.1') + fk.amt('0.2'), fk.amt('0.3')); });
test('DOCTYPE refusé', () => { assert.throws(() => fk.parse('<!DOCTYPE x [<!ENTITY a "b">]><x/>')); });
test('XML mal formé refusé', () => { assert.throws(() => fk.parse('<a><b></a>')); });
test('ZUGFeRD 1.0 signalé non pris en charge', () => { assert.strictEqual(fk.detecter('<rsm:CrossIndustryDocument xmlns:rsm="x"/>').profil, 'non pris en charge'); });
test('profil Factur-X détecté', () => {
  const x = '<rsm:CrossIndustryInvoice xmlns:rsm="r" xmlns:ram="a"><rsm:ExchangedDocumentContext><ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:basic</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter></rsm:ExchangedDocumentContext></rsm:CrossIndustryInvoice>';
  assert.strictEqual(fk.detecter(x).profil, 'basic');
});
test('client API : envoi, clé et langue (serveur local simulé)', async () => {
  let recu;
  const srv = http.createServer((req, res) => {
    let b = ''; req.on('data', (d) => (b += d)); req.on('end', () => { recu = { url: req.url, auth: req.headers.authorization, b }; res.setHeader('Content-Type', 'application/json'); res.end('{"verdict":"valide"}'); });
  });
  await new Promise((ok) => srv.listen(18432, '127.0.0.1', ok));
  try {
    const r = await fk.validerViaApi('http://127.0.0.1:18432/', 'abc', { cle: 'K', langue: 'de' });
    assert.strictEqual(r.verdict, 'valide');
    assert.deepStrictEqual(recu, { url: '/valider?langue=de', auth: 'Bearer K', b: 'abc' });
  } finally { srv.close(); }
});
