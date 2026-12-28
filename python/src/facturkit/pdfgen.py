"""Génération de PDF Factur-X / ZUGFeRD (PDF/A-3b + XML CII intégré) — profils MINIMUM, BASIC WL, BASIC, EN 16931, EXTENDED.
Dépendances optionnelles : reportlab (mise en page), pikepdf (assemblage PDF/A-3b), Pillow (profil sRGB).
Contrôle technique, pas une certification : valider la sortie avec facturkit.valider() et veraPDF."""
import datetime as dt, io, os, re
from decimal import Decimal, ROUND_HALF_UP
from lxml import etree

PROFILS = {  # clé -> (identifiant de ligne directrice CII, ConformanceLevel XMP, AFRelationship)
    "MINIMUM": ("urn:factur-x.eu:1p0:minimum", "MINIMUM", "Data"),
    "BASICWL": ("urn:factur-x.eu:1p0:basicwl", "BASIC WL", "Data"),
    "BASIC": ("urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic", "BASIC", "Alternative"),
    "EN16931": ("urn:cen.eu:en16931:2017", "EN 16931", "Alternative"),
    "EXTENDED": ("urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended", "EXTENDED", "Alternative"),
}
NS = {"rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100", "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
      "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100", "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100", "xs": "http://www.w3.org/2001/XMLSchema"}
D2 = Decimal("0.01")
def q2(x): return Decimal(x).quantize(D2, ROUND_HALF_UP)
def fmt(x): return f"{q2(x):.2f}"

class FactureInvalide(ValueError): pass

def calculer(f):
    """Totaux EN 16931 par arithmétique décimale (BR-CO-10 à BR-CO-16). Renvoie un dict de Decimal."""
    lignes = []
    for i, l in enumerate(f["lignes"], 1):
        net = q2(Decimal(str(l["qte"])) * Decimal(str(l["prix"]))); lignes.append({**l, "id": i, "net": net})
    groupes = {}
    for l in lignes: groupes.setdefault((l.get("cat", "S"), Decimal(str(l["tva"]))), Decimal("0")); groupes[(l.get("cat", "S"), Decimal(str(l["tva"])))] += l["net"]
    r = f.get("remise"); remise = q2(r["montant"]) if r else Decimal("0")
    if r:
        k = (r.get("cat", "S"), Decimal(str(r["tva"])))
        if k not in groupes: raise FactureInvalide("la remise doit porter sur une catégorie/taux de TVA présent dans les lignes")
        groupes[k] -= remise
    taxes = [(c, t, b, q2(b * t / 100)) for (c, t), b in sorted(groupes.items(), key=lambda x: (x[0][0], x[0][1]))]
    somme_lignes = sum((l["net"] for l in lignes), Decimal("0")); base = somme_lignes - remise; tva = sum((x[3] for x in taxes), Decimal("0"))
    return {"lignes": lignes, "taxes": taxes, "somme_lignes": somme_lignes, "remise": remise, "base": base, "tva": tva, "total": base + tva, "du": base + tva}

def _e(parent, tag, text=None, **attrs):
    pre, name = tag.split(":"); e = etree.SubElement(parent, "{%s}%s" % (NS[pre], name))
    for k, v in attrs.items(): e.set(k, v)
    if text is not None: e.text = str(text)
    return e

def _date(parent, tag, d):
    e = _e(parent, tag); _e(e, "qdt:DateTimeString" if tag == "ram:FormattedIssueDateTime" else "udt:DateTimeString", d.strftime("%Y%m%d"), format="102"); return e

def construire_xml(f, profil):
    """XML CII (UN/CEFACT D16B) du profil demandé, ordre des éléments conforme aux XSD Factur-X."""
    if profil not in PROFILS: raise FactureInvalide(f"profil inconnu : {profil} (attendus : {', '.join(PROFILS)})")
    c = calculer(f); date = f["date"] if isinstance(f["date"], dt.date) else dt.date.fromisoformat(f["date"]); devise = f.get("devise", "EUR")
    niveau = list(PROFILS).index(profil)       # 0 MINIMUM, 1 BASIC WL, 2 BASIC, 3 EN16931, 4 EXTENDED
    root = etree.Element("{%s}CrossIndustryInvoice" % NS["rsm"], nsmap={k: v for k, v in NS.items() if k != "xs"})
    ctx = _e(root, "rsm:ExchangedDocumentContext"); _e(_e(ctx, "ram:GuidelineSpecifiedDocumentContextParameter"), "ram:ID", PROFILS[profil][0])
    doc = _e(root, "rsm:ExchangedDocument"); _e(doc, "ram:ID", f["numero"]); _e(doc, "ram:TypeCode", f.get("type", 380)); _date(doc, "ram:IssueDateTime", date)
    if niveau >= 1 and f.get("note"): _e(_e(doc, "ram:IncludedNote"), "ram:Content", f["note"])
    tr = _e(root, "rsm:SupplyChainTradeTransaction")
    if niveau >= 2:
        for l in c["lignes"]:
            li = _e(tr, "ram:IncludedSupplyChainTradeLineItem"); _e(_e(li, "ram:AssociatedDocumentLineDocument"), "ram:LineID", l["id"])
            pr = _e(li, "ram:SpecifiedTradeProduct"); _e(pr, "ram:Name", l["nom"])
            if niveau == 4 and l.get("description"): _e(pr, "ram:Description", l["description"])
            _e(_e(_e(li, "ram:SpecifiedLineTradeAgreement"), "ram:NetPriceProductTradePrice"), "ram:ChargeAmount", f"{Decimal(str(l['prix'])):f}")
            _e(_e(li, "ram:SpecifiedLineTradeDelivery"), "ram:BilledQuantity", f"{Decimal(str(l['qte'])):f}", unitCode=l.get("unite", "C62"))
            st = _e(li, "ram:SpecifiedLineTradeSettlement"); tx = _e(st, "ram:ApplicableTradeTax"); _e(tx, "ram:TypeCode", "VAT"); _e(tx, "ram:CategoryCode", l.get("cat", "S"))
            _e(tx, "ram:RateApplicablePercent", fmt(l["tva"])); _e(_e(st, "ram:SpecifiedTradeSettlementLineMonetarySummation"), "ram:LineTotalAmount", fmt(l["net"]))
    ag = _e(tr, "ram:ApplicableHeaderTradeAgreement")
    if f.get("reference_acheteur"): _e(ag, "ram:BuyerReference", f["reference_acheteur"])
    for tag, p in (("ram:SellerTradeParty", f["vendeur"]), ("ram:BuyerTradeParty", f["acheteur"])):
        t = _e(ag, tag); _e(t, "ram:Name", p["nom"])
        siren = re.sub(r"\s", "", str(p.get("siren") or p.get("siret") or ""))[:9]      # BT-30 / BT-47 : SIREN, 9 chiffres, schéma 0002
        if siren: _e(_e(t, "ram:SpecifiedLegalOrganization"), "ram:ID", siren, schemeID="0002")
        a = _e(t, "ram:PostalTradeAddress")
        if niveau >= 1:
            _e(a, "ram:PostcodeCode", p["adresse"]["cp"]); _e(a, "ram:LineOne", p["adresse"]["rue"]); _e(a, "ram:CityName", p["adresse"]["ville"])
        _e(a, "ram:CountryID", p["adresse"]["pays"])
        if p.get("tva"): _e(_e(t, "ram:SpecifiedTaxRegistration"), "ram:ID", p["tva"], schemeID="VA")
    if f.get("commande"): _e(_e(ag, "ram:BuyerOrderReferencedDocument"), "ram:IssuerAssignedID", f["commande"])
    dl = _e(tr, "ram:ApplicableHeaderTradeDelivery")
    if niveau >= 1 and f.get("livraison"):
        s = _e(dl, "ram:ShipToTradeParty")
        if niveau >= 3: _e(s, "ram:Name", f["livraison"]["nom"])
        a = _e(s, "ram:PostalTradeAddress")
        if niveau >= 3: _e(a, "ram:PostcodeCode", f["livraison"]["cp"]); _e(a, "ram:LineOne", f["livraison"]["rue"]); _e(a, "ram:CityName", f["livraison"]["ville"])
        _e(a, "ram:CountryID", f["livraison"]["pays"])
    if niveau >= 1 and f.get("date_livraison"):
        _date(_e(dl, "ram:ActualDeliverySupplyChainEvent"), "ram:OccurrenceDateTime", dt.date.fromisoformat(f["date_livraison"]))
    se = _e(tr, "ram:ApplicableHeaderTradeSettlement"); _e(se, "ram:InvoiceCurrencyCode", devise)
    p = f.get("paiement")
    if niveau >= 1 and p and p.get("iban"):
        pm = _e(se, "ram:SpecifiedTradeSettlementPaymentMeans"); _e(pm, "ram:TypeCode", "58")
        _e(_e(pm, "ram:PayeePartyCreditorFinancialAccount"), "ram:IBANID", p["iban"])
        if p.get("bic") and niveau >= 3: _e(_e(pm, "ram:PayeeSpecifiedCreditorFinancialInstitution"), "ram:BICID", p["bic"])
    if niveau >= 1:
        for cat, taux, base, tva in c["taxes"]:
            tx = _e(se, "ram:ApplicableTradeTax"); _e(tx, "ram:CalculatedAmount", fmt(tva)); _e(tx, "ram:TypeCode", "VAT")
            if cat in ("E", "K", "AE", "G", "O") and f.get("exoneration"): _e(tx, "ram:ExemptionReason", f["exoneration"])
            _e(tx, "ram:BasisAmount", fmt(base)); _e(tx, "ram:CategoryCode", cat); _e(tx, "ram:RateApplicablePercent", fmt(taux))
        if f.get("remise"):
            r = f["remise"]; al = _e(se, "ram:SpecifiedTradeAllowanceCharge"); _e(_e(al, "ram:ChargeIndicator"), "udt:Indicator", "false"); _e(al, "ram:ActualAmount", fmt(r["montant"]))
            _e(al, "ram:Reason", r.get("motif", "Remise")); ct = _e(al, "ram:CategoryTradeTax"); _e(ct, "ram:TypeCode", "VAT"); _e(ct, "ram:CategoryCode", r.get("cat", "S")); _e(ct, "ram:RateApplicablePercent", fmt(r["tva"]))
        if p and p.get("echeance"):
            pt = _e(se, "ram:SpecifiedTradePaymentTerms")
            if p.get("conditions"): _e(pt, "ram:Description", p["conditions"])
            _date(pt, "ram:DueDateDateTime", dt.date.fromisoformat(p["echeance"]))
    ms = _e(se, "ram:SpecifiedTradeSettlementHeaderMonetarySummation")
    if niveau >= 1:
        _e(ms, "ram:LineTotalAmount", fmt(c["somme_lignes"]))
        if c["remise"]: _e(ms, "ram:AllowanceTotalAmount", fmt(c["remise"]))
    _e(ms, "ram:TaxBasisTotalAmount", fmt(c["base"])); _e(ms, "ram:TaxTotalAmount", fmt(c["tva"]), currencyID=devise)
    _e(ms, "ram:GrandTotalAmount", fmt(c["total"])); _e(ms, "ram:DuePayableAmount", fmt(c["du"]))
    if niveau >= 1 and f.get("facture_origine"):
        io_ = _e(se, "ram:InvoiceReferencedDocument"); _e(io_, "ram:IssuerAssignedID", f["facture_origine"]["numero"]); _date(io_, "ram:FormattedIssueDateTime", dt.date.fromisoformat(f["facture_origine"]["date"]))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)

L = {"fr": dict(t380="FACTURE", t381="AVOIR", n="N°", date="Date", seller="Vendeur", buyer="Client", desc="Désignation", qty="Qté", pu="P.U. HT", tva="TVA", ht="Total HT", base="Base HT", tax="TVA", total="Total TTC", due="Net à payer",
                remise="Remise", pay="Règlement par virement", echeance="Échéance", ref="Facture d'origine", prof="Facture électronique Factur-X, profil"),
     "en": dict(t380="INVOICE", t381="CREDIT NOTE", n="No.", date="Date", seller="Seller", buyer="Buyer", desc="Description", qty="Qty", pu="Unit price", tva="VAT", ht="Net total", base="Net", tax="VAT", total="Total", due="Amount due",
                remise="Discount", pay="Payment by bank transfer", echeance="Due date", ref="Original invoice", prof="Electronic invoice Factur-X, profile"),
     "de": dict(t380="RECHNUNG", t381="GUTSCHRIFT", n="Nr.", date="Datum", seller="Verkäufer", buyer="Käufer", desc="Bezeichnung", qty="Menge", pu="Einzelpreis", tva="USt", ht="Netto", base="Netto", tax="USt", total="Gesamt", due="Zahlbetrag",
                remise="Rabatt", pay="Zahlung per Überweisung", echeance="Fällig", ref="Ursprungsrechnung", prof="Elektronische Rechnung Factur-X, Profil")}

def pdf_visuel(f, profil, langue="fr"):
    """Page A4 lisible (reportlab, DejaVu incorporée). Les montants imprimés viennent du même calcul que le XML."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    fd = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "")
    for n, fn in (("DV", "DejaVuSans.ttf"), ("DVB", "DejaVuSans-Bold.ttf")):
        if n not in pdfmetrics.getRegisteredFontNames(): pdfmetrics.registerFont(TTFont(n, fd + fn))
    t = L[langue]; c = calculer(f); dv = f.get("devise", "EUR"); buf = io.BytesIO(); date = f["date"] if isinstance(f["date"], dt.date) else dt.date.fromisoformat(f["date"])
    cv = canvas.Canvas(buf, pagesize=A4, invariant=1, pageCompression=1, initialFontName="DV"); W, H = A4
    cv.setTitle(f"{t['t%d' % f.get('type', 380)]} {f['numero']}"); cv.setAuthor(f["vendeur"]["nom"])
    cv.setFont("DVB", 20); cv.drawString(40, H-60, t["t%d" % f.get("type", 380)]); cv.setFont("DV", 10); cv.drawString(40, H-78, f"{t['n']} {f['numero']}    {t['date']} {date.strftime('%d/%m/%Y')}")
    if f.get("facture_origine"): cv.drawString(40, H-92, f"{t['ref']} {f['facture_origine']['numero']} ({dt.date.fromisoformat(f['facture_origine']['date']).strftime('%d/%m/%Y')})")
    for x, k, p in ((40, "seller", f["vendeur"]), (310, "buyer", f["acheteur"])):
        cv.setFont("DVB", 10); cv.drawString(x, H-125, t[k]); cv.setFont("DV", 9); y = H-139
        for ln in (p["nom"], f"{p['adresse']['rue']}", f"{p['adresse']['cp']} {p['adresse']['ville']} ({p['adresse']['pays']})", f"SIRET {p['siret']}" if p.get("siret") else "", f"TVA {p['tva']}" if p.get("tva") else ""):
            if ln: cv.drawString(x, y, ln); y -= 12
    cols = (40, 300, 350, 430, 500)
    def entete(y):
        cv.setFont("DVB", 9)
        for x, h in zip(cols, (t["desc"], t["qty"], t["pu"], t["tva"], t["ht"])): cv.drawString(x, y, h)
        cv.line(40, y-4, W-40, y-4); cv.setFont("DV", 9); return y-18
    def pied(): cv.setFont("DV", 7); cv.drawString(40, 30, f"{t['prof']} {PROFILS[profil][1]} — PDF/A-3b"); cv.drawRightString(W-40, 30, f"{f['numero']} — {cv.getPageNumber()}")
    def suite(): pied(); cv.showPage(); cv.setFont("DV", 9); return H-60
    y = entete(H-230)
    for l in c["lignes"]:
        if y < 60: y = entete(suite())
        cv.drawString(40, y, str(l["nom"])[:48]); cv.drawString(300, y, f"{Decimal(str(l['qte'])):f}"); cv.drawString(350, y, f"{q2(l['prix']):.2f}"); cv.drawString(430, y, f"{q2(l['tva']):.2f} %"); cv.drawRightString(W-40, y, f"{l['net']:.2f}"); y -= 14
    if c["remise"]: cv.drawString(40, y, f.get("remise", {}).get("motif", t["remise"])); cv.drawRightString(W-40, y, f"-{c['remise']:.2f}"); y -= 14
    if y - 10 - 13*len(c["taxes"]) - 50 - 39 < 50: y = suite()  # bloc des totaux jamais coupé
    y -= 10; cv.line(300, y+8, W-40, y+8)
    for cat, taux, base, tva in c["taxes"]: cv.drawString(300, y, f"{t['base']} {taux:.2f} % ({cat})"); cv.drawRightString(W-130, y, f"{base:.2f}"); cv.drawString(W-120, y, f"{t['tax']} {tva:.2f}"); y -= 13
    cv.setFont("DVB", 10); cv.drawString(300, y-4, t["total"]); cv.drawRightString(W-40, y-4, f"{c['total']:.2f} {dv}"); cv.drawString(300, y-20, t["due"]); cv.drawRightString(W-40, y-20, f"{c['du']:.2f} {dv}"); y -= 50
    cv.setFont("DV", 9); p = f.get("paiement") or {}
    if p.get("iban"): cv.drawString(40, y, f"{t['pay']} : {p['iban']}" + (f"  BIC {p['bic']}" if p.get("bic") else "")); y -= 13
    if p.get("echeance"): cv.drawString(40, y, f"{t['echeance']} : {dt.date.fromisoformat(p['echeance']).strftime('%d/%m/%Y')}"); y -= 13
    if f.get("exoneration"): cv.drawString(40, y, f["exoneration"]); y -= 13
    pied(); cv.showPage(); cv.save(); return buf.getvalue()

XMP = """<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"><pdfaid:part>3</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance></rdf:Description>
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title><rdf:Alt><rdf:li xml:lang="x-default">{titre}</rdf:li></rdf:Alt></dc:title><dc:creator><rdf:Seq><rdf:li>{auteur}</rdf:li></rdf:Seq></dc:creator><dc:description><rdf:Alt><rdf:li xml:lang="x-default">Factur-X {niveau}</rdf:li></rdf:Alt></dc:description></rdf:Description>
<rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/"><pdf:Producer>facturkit pdfgen</pdf:Producer></rdf:Description>
<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/"><xmp:CreatorTool>facturkit pdfgen</xmp:CreatorTool><xmp:CreateDate>{date}</xmp:CreateDate><xmp:ModifyDate>{date}</xmp:ModifyDate><xmp:MetadataDate>{date}</xmp:MetadataDate></rdf:Description>
<rdf:Description rdf:about="" xmlns:fx="urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#"><fx:DocumentType>INVOICE</fx:DocumentType><fx:DocumentFileName>factur-x.xml</fx:DocumentFileName><fx:Version>1.0</fx:Version><fx:ConformanceLevel>{niveau}</fx:ConformanceLevel></rdf:Description>
<rdf:Description rdf:about="" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/" xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#"><pdfaExtension:schemas><rdf:Bag><rdf:li rdf:parseType="Resource"><pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema><pdfaSchema:namespaceURI>urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#</pdfaSchema:namespaceURI><pdfaSchema:prefix>fx</pdfaSchema:prefix><pdfaSchema:property><rdf:Seq>
{props}</rdf:Seq></pdfaSchema:property></rdf:li></rdf:Bag></pdfaExtension:schemas></rdf:Description>
</rdf:RDF></x:xmpmeta>
<?xpacket end="w"?>"""
PROP = '<rdf:li rdf:parseType="Resource"><pdfaProperty:name>{n}</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType><pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>{d}</pdfaProperty:description></rdf:li>\n'

def assembler(pdf_octets, xml_octets, profil, titre, auteur, date):
    """PDF visuel + XML -> PDF/A-3b Factur-X (XMP, OutputIntent sRGB, pièce jointe factur-x.xml avec /AFRelationship et /AF)."""
    import pikepdf
    from pikepdf import Name, Dictionary, Array, String, Stream
    from PIL import ImageCms
    if profil not in PROFILS: raise FactureInvalide(f"profil inconnu : {profil}")
    pdf = pikepdf.open(io.BytesIO(pdf_octets)); d = f"{date:%Y-%m-%d}T12:00:00+00:00"; esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    props = "".join(PROP.format(n=n, d=ds) for n, ds in (("DocumentFileName", "name of the embedded XML invoice file"), ("DocumentType", "INVOICE"), ("Version", "The actual version of the Factur-X XML schema"), ("ConformanceLevel", "The conformance level of the embedded Factur-X data")))
    xmp = XMP.format(titre=esc(titre), auteur=esc(auteur), niveau=PROFILS[profil][1], date=d, props=props).encode("utf-8")
    md = Stream(pdf, xmp); md.Type = Name.Metadata; md.Subtype = Name.XML; pdf.Root.Metadata = md
    if "/Info" in pdf.trailer: del pdf.trailer["/Info"]
    icc = Stream(pdf, ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()); icc.N = 3
    pdf.Root.OutputIntents = Array([Dictionary(Type=Name.OutputIntent, S=Name("/GTS_PDFA1"), OutputConditionIdentifier=String("sRGB"), Info=String("sRGB built-in"), DestOutputProfile=icc)])
    cd = f"D:{date:%Y%m%d}120000Z"
    spec = pikepdf.AttachedFileSpec(pdf, xml_octets, mime_type="text/xml", description="Factur-X invoice", filename="factur-x.xml", creation_date=cd, mod_date=cd, relationship=Name("/" + PROFILS[profil][2]))
    pdf.attachments["factur-x.xml"] = spec; pdf.Root.AF = Array([spec.obj])
    out = io.BytesIO(); pdf.save(out, deterministic_id=True, object_stream_mode=pikepdf.ObjectStreamMode.disable, compress_streams=True, min_version="1.7"); return out.getvalue()

def generer_pdf(f, profil="EN16931", langue="fr"):
    """Facture (dict, exemple dans LISEZMOI.md) -> (pdf_octets, xml_octets). Lève FactureInvalide si incohérente."""
    if langue not in L: raise FactureInvalide(f"langue inconnue : {langue}")
    if not f.get("lignes"): raise FactureInvalide("au moins une ligne")
    if f.get("type", 380) not in (380, 381): raise FactureInvalide("type : 380 (facture) ou 381 (avoir)")
    xml = construire_xml(f, profil); date = f["date"] if isinstance(f["date"], dt.date) else dt.date.fromisoformat(f["date"])
    titre = f"{L[langue]['t%d' % f.get('type', 380)]} {f['numero']}"
    return assembler(pdf_visuel(f, profil, langue), xml, profil, titre, f["vendeur"]["nom"], date), xml

def extraire_xml(pdf_octets):
    """Extrait factur-x.xml (ou zugferd-invoice.xml) d'un PDF Factur-X. None si absent."""
    import pikepdf
    with pikepdf.open(io.BytesIO(pdf_octets)) as p:
        for n in ("factur-x.xml", "zugferd-invoice.xml", "ZUGFeRD-invoice.xml", "xrechnung.xml"):
            if n in p.attachments: return p.attachments[n].get_file().read_bytes()
    return None

if __name__ == "__main__":   # python -m facturkit.pdfgen facture.json PROFIL sortie.pdf [fr|en|de]
    import json, sys
    if len(sys.argv) < 4: sys.exit("usage : python -m facturkit.pdfgen facture.json PROFIL sortie.pdf [fr|en|de]")
    try:
        pdf, xml = generer_pdf(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2], sys.argv[4] if len(sys.argv) > 4 else "fr")
    except FactureInvalide as e: sys.exit(f"Erreur : {e}")
    open(sys.argv[3], "wb").write(pdf); open(sys.argv[3].rsplit(".", 1)[0] + ".xml", "wb").write(xml); print(f"{sys.argv[3]} ({len(pdf)} octets)")
