"""Moteur de validation : PDF Factur-X, XML CII, XML UBL. Retourne un rapport (dict) en français."""
from urllib.parse import unquote
import hashlib, io, os, re, tempfile, time
import lxml.etree as ET
from . import briques, catalogue, coherence, MENTION, VERSION

TAILLE_MAX = int(os.environ.get("VALIDFACTURE_TAILLE_MAX", 10 * 1024 * 1024))
NOMS_XML_FACTURX = ("factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml", "order-x.xml")
PROFILS = {  # clé -> (libellé, dossier XSD, fichier XSD, xslt de profil)
    "minimum": ("MINIMUM", "facturx-minimum", "Factur-X_MINIMUM.xsd", "Factur-X_1.09_MINIMUM.xsl"),
    "basicwl": ("BASIC WL", "facturx-basicwl", "Factur-X_BASICWL.xsd", "FACTUR-X_BASIC-WL.xslt"),
    "basic": ("BASIC", "facturx-basic", "Factur-X_BASIC.xsd", "Factur-X_1.09_BASIC.xsl"),
    "en16931": ("EN 16931", "facturx-en16931", "Factur-X_EN16931.xsd", "FACTUR-X_EN16931.xslt"),
    "extended": ("EXTENDED", "facturx-extended", "Factur-X_EXTENDED.xsd", "FACTUR-X_EXTENDED.xslt"),
    "xrechnung": ("XRECHNUNG", "facturx-en16931", "Factur-X_EN16931.xsd", None),  # ZUGFeRD 2.x profil XRECHNUNG (L0, 15/12/2026)
}
XMP_NIVEAUX = {"MINIMUM": "minimum", "BASIC WL": "basicwl", "BASIC": "basic", "EN 16931": "en16931", "EN16931": "en16931", "EXTENDED": "extended", "XRECHNUNG": "xrechnung"}
_xsd_cache = {}


class Rapport:
    def __init__(self, nom, taille):
        self.nom, self.taille = nom, taille
        self.constats, self.controles = [], []
        self.format, self.profil, self.indice = None, None, None

    def ajouter(self, code, gravite, cause, correction, champ="", source="", emplacement="", officiel=""):
        champs = [c for c in re.findall(r"B[TG]-\d+", champ)]
        self.constats.append({"code": code, "gravite": gravite, "champ": champ,
                              "libelle_champ": " / ".join(catalogue.CHAMPS.get(c, "") for c in champs if catalogue.CHAMPS.get(c)),
                              "cause": cause, "correction": correction, "emplacement": emplacement, "controle": source, "message_officiel": officiel})

    def controle(self, nom, statut, detail=""):
        self.controles.append({"nom": nom, "statut": statut, "detail": detail})

    def en_dict(self, duree):
        n_err = sum(1 for c in self.constats if c["gravite"] == "erreur")
        n_av = sum(1 for c in self.constats if c["gravite"] == "avertissement")
        incomplet = any(c["statut"] == "indisponible" for c in self.controles)
        n_off = sum(1 for c in self.constats if c["gravite"] == "erreur" and c["controle"] != "Cohérence métier")
        if n_off:
            verdict = "non_conforme"
        elif n_err:
            verdict = "incoherences"  # techniquement valide d'après les contrôles officiels, mais incohérences métier
        elif incomplet:
            verdict = "non_verifiable"
        else:
            verdict = "conforme"
        return {"version_service": VERSION, "fichier": {"nom": self.nom, "taille_octets": self.taille}, "format": self.format, "profil": self.profil,
                "verdict": verdict, "erreurs": n_err, "avertissements": n_av, "duree_ms": int(duree * 1000),
                "controles": self.controles, "constats": self.constats, "mention": MENTION}


class _CheminsLongs(ET.Resolver):
    """Windows : libxml2 n'ouvre pas les schémas importés dont le chemin dépasse 260 caractères."""
    def resolve(self, url, pubid, context):
        chemin = os.path.abspath(unquote(re.sub(r"^file:/+", "", url)))
        try:
            with open("\\\\?\\" + chemin, "rb") as f:
                return self.resolve_string(f.read(), context, base_url=url)
        except OSError:
            return None


def _xsd(chemin):
    s = _xsd_cache.get(chemin)
    if s is None:
        analyseur = ET.XMLParser(no_network=True)
        if os.name == "nt":
            analyseur.resolvers.add(_CheminsLongs())
        s = ET.XMLSchema(ET.parse(chemin, analyseur))
        _xsd_cache[chemin] = s
    return s


def _local(e):
    return e.tag.split("}")[-1] if isinstance(e.tag, str) else ""


def detecter_profil(racine):
    """Retourne (famille, profil, indice_BT24)."""
    nom = _local(racine)
    if nom == "CrossIndustryInvoice":
        ids = [e.text.strip() for e in racine.iter() if _local(e) == "ID" and e.getparent() is not None and _local(e.getparent()) == "GuidelineSpecifiedDocumentContextParameter" and e.text]
        g = ids[0] if ids else None
        if g is None:
            return "CII", None, None
        m = re.search(r"urn:factur-x\.eu:1p0:(minimum|basicwl|basic|en16931|extended)", g)
        if m:
            return "CII", m.group(1), g
        if "urn:xeinkauf.de:kosit:xrechnung" in g:
            return "CII", "xrechnung", g
        if g.startswith("urn:cen.eu:en16931:2017") or "xeinkauf.de" in g or "peppol" in g.lower():
            return "CII", "en16931", g
        return "CII", "inconnu", g
    if nom in ("Invoice", "CreditNote"):
        ids = [e.text.strip() for e in racine if _local(e) == "CustomizationID" and e.text]
        return "UBL", "en16931", (ids[0] if ids else None)
    if nom == "CrossIndustryDocument":
        return "ZUGFERD1", None, None
    return None, None, None


def _lisible_location(loc):
    if not loc:
        return ""
    noms = re.findall(r"Q\{[^}]*\}([\w.-]+)(?:\[(\d+)\])?", loc) or re.findall(r"/(?:\*:|[\w-]+:)?([\w.-]+)(?:\[(\d+)\])?", loc)
    return "/" + "/".join(n + ("[%s]" % i if i and i != "1" else "") for n, i in noms)


def _meme_endroit(a, b):
    """Deux emplacements désignent le même endroit si l'un est le préfixe de l'autre (la racine « / » couvre tout)."""
    return a == b or a.startswith(b) or b.startswith(a)


def _traduire_svrl(svrl, rapport, source):
    racine = ET.fromstring(svrl.encode("utf-8"))
    vus = set()
    for fa in racine.iter("{http://purl.oclc.org/dsdl/svrl}failed-assert"):
        texte = " ".join("".join(fa.itertext()).split())
        rid = fa.get("id") or ""
        m = re.match(r"\[([\w-]+)\]-?\s*(.*)", texte)
        if not rid and m:
            rid = m.group(1)
        if m and not rid:
            rid = m.group(1)
        corps = m.group(2) if m else texte
        flag = (fa.get("flag") or "fatal").lower()
        gravite = "avertissement" if flag in ("warning", "information", "info") else "erreur"
        loc = _lisible_location(fa.get("location"))
        cle = (rid, loc)
        if cle in vus:
            continue
        deja = next((c for c in rapport.constats if rid and c["code"] == rid and _meme_endroit(c["emplacement"], loc)), None)
        if deja is not None:  # même règle déjà signalée par un autre contrôle (profil Factur-X + règles CEN)
            if len(loc) > len(deja["emplacement"]):
                deja["emplacement"] = loc  # on garde l'emplacement le plus précis
            continue
        vus.add(cle)
        if rid in catalogue.REGLES:
            champs, cause, corr = catalogue.REGLES[rid]
        elif catalogue.traduire_structurelle(rid, corps):
            champs = ", ".join(dict.fromkeys(re.findall(r"\b(?:BT|BG)-\d+", corps)))
            cause, corr = catalogue.traduire_structurelle(rid, corps)
        else:
            champs = ", ".join(dict.fromkeys(re.findall(r"\b(?:BT|BG)-\d+", corps)))
            famille = next((v for k, v in catalogue.CAT_PAR_FAMILLE.items() if rid.startswith(k)), None)
            cause = (famille + " " if famille else "Règle de la norme non respectée. ") + "Texte officiel (en anglais) : « %s »" % corps
            corr = "Corrigez le(s) champ(s) concerné(s)%s en vous reportant au texte officiel de la règle %s ; l'emplacement exact est indiqué dans le fichier." % (
                " (" + champs + ")" if champs else "", rid or "?")
        rapport.ajouter(rid or "SCHEMATRON", gravite, cause, corr, champ=champs, source=source, emplacement=loc, officiel=corps)


def _traduire_xsd(msg):
    m = re.search(r"Element '(?:\{[^}]*\})?([\w.-]+)'.*?Missing child element\(s\)\. Expected is (?:one of )?\( (?:\{[^}]*\})?([\w.-]+)", msg)
    if m:
        return "L'élément « %s » est incomplet : l'élément « %s » est obligatoire à cet endroit." % (m.group(1), m.group(2)), "Ajoutez l'élément « %s » dans « %s »." % (m.group(2), m.group(1))
    m = re.search(r"Element '(?:\{[^}]*\})?([\w.-]+)': This element is not expected\. Expected is (?:one of )?\( (?:\{[^}]*\})?([\w.-]+)", msg)
    if m:
        return "L'élément « %s » est mal placé ou hors profil (attendu : « %s »)." % (m.group(1), m.group(2)), "Déplacez ou retirez « %s » ; vérifiez l'ordre des éléments et le profil déclaré." % m.group(1)
    m = re.search(r"Element '(?:\{[^}]*\})?([\w.-]+)': '([^']*)' is not a valid value", msg)
    if m:
        return "La valeur « %s » de l'élément « %s » n'est pas valide pour son type (format, liste de codes ou décimales)." % (m.group(2)[:40], m.group(1)), "Corrigez la valeur de « %s » (dates AAAAMMJJ, montants avec point décimal, codes autorisés)." % m.group(1)
    m = re.search(r"Element '(?:\{[^}]*\})?([\w.-]+)': \[facet '(\w+)'\]", msg)
    if m:
        return "La valeur de l'élément « %s » viole une contrainte de format (%s)." % (m.group(1), m.group(2)), "Respectez le format attendu pour « %s » (longueur, motif, nombre de décimales)." % m.group(1)
    m = re.search(r"Element '(?:\{[^}]*\})?([\w.-]+)': No matching global declaration", msg)
    if m:
        return "L'élément racine ou un élément « %s » n'existe pas dans ce schéma." % m.group(1), "Vérifiez la syntaxe (CII ou UBL) et le profil déclaré."
    m = re.search(r"Attribute '([\w.-]+)'.*?(?:is required|not allowed)", msg)
    if m:
        return "L'attribut « %s » est absent ou interdit à cet endroit." % m.group(1), "Ajoutez (ou retirez) l'attribut « %s »." % m.group(1)
    return "Le XML ne respecte pas le schéma (XSD). Message technique : %s" % msg[:200], "Corrigez la structure indiquée ; comparez avec un exemple officiel du même profil."


def _artefacts_110(profil):
    from ..ressources import dossier
    base = dossier() / "facturx-1.10"
    if not base.is_dir():
        return None
    profils = {"minimum": (0, "MINIMUM"), "basicwl": (1, "BASICWL"),
               "basic": (2, "BASIC"), "en16931": (3, "EN16931"), "extended": (4, "EXTENDED")}
    numero, nom = profils[profil]
    sous = base / f"{numero}_Factur-X_1.10.0_{nom}"
    xslt = "BASIC-WL" if nom == "BASICWL" else nom
    return (str(sous / f"Factur-X_1.10.0_{nom}.xsd"),
            str(sous / f"_XSLT_{xslt}" / f"FACTUR-X_{xslt}.xslt"))


def _controle_xsd(octets, racine, famille, profil, rapport):
    d = briques.dossier_facturx()
    artefacts = _artefacts_110(profil) if famille == "CII" and profil in PROFILS and profil != "xrechnung" else None
    if not d and not artefacts:
        rapport.controle("Schéma XSD", "indisponible", "paquet « factur-x » non installé (scripts/installer_briques.py)")
        return
    if artefacts:
        chemin = artefacts[0]
    elif famille == "UBL":
        chemin = os.path.join(d, "ubl-2.1", "maindoc", "UBL-%s-2.1.xsd" % _local(racine))
    else:
        p = profil if profil in PROFILS else "en16931"
        chemin = os.path.join(d, PROFILS[p][1], PROFILS[p][2])
    try:
        xsd = _xsd(chemin)
        doc = ET.parse(io.BytesIO(octets))
        ok = xsd.validate(doc)
    except (ET.XMLSyntaxError, OSError) as e:
        rapport.controle("Schéma XSD", "indisponible", str(e)[:100])
        return
    if ok:
        rapport.controle("Schéma XSD", "ok")
        return
    n = 0
    for e in xsd.error_log:
        if n >= 25:
            break
        cause, corr = _traduire_xsd(e.message)
        rapport.ajouter("XSD-001", "erreur", cause, corr, source="Schéma XSD", emplacement="ligne %s" % e.line)
        n += 1
    rapport.controle("Schéma XSD", "erreur", "%d anomalie(s) de structure" % len(xsd.error_log))


def _controle_schematron(octets, famille, profil, rapport):
    d = briques.dossier_facturx()
    taches = []
    if famille == "CII":
        artefacts = _artefacts_110(profil) if profil in PROFILS and profil != "xrechnung" else None
        if artefacts:
            taches.append(("Règles Factur-X 1.10 %s" % PROFILS[profil][0], artefacts[1]))
        elif profil in PROFILS and d and PROFILS[profil][3]:
            xs = os.path.join(d, PROFILS[profil][1], PROFILS[profil][3])
            taches.append(("Règles du profil Factur-X %s" % PROFILS[profil][0], xs))
        elif profil in PROFILS and PROFILS[profil][3]:
            rapport.controle("Règles du profil Factur-X", "indisponible", "paquet « factur-x » non installé")
        if profil in ("en16931", "xrechnung", "inconnu", None):
            x = briques.xslt_cen("CII")
            if x:
                taches.append(("Règles EN 16931 (CII)", x))
            else:
                rapport.controle("Règles EN 16931 (CII)", "indisponible", "schematrons CEN non installés (scripts/installer_briques.py)")
    else:
        x = briques.xslt_cen("UBL")
        if x:
            taches.append(("Règles EN 16931 (UBL)", x))
        else:
            rapport.controle("Règles EN 16931 (UBL)", "indisponible", "schematrons CEN non installés (scripts/installer_briques.py)")
    for nom, xs in taches:
        try:
            svrl = briques.transformer(xs, octets)
        except Exception as e:  # noqa : erreur Saxon
            rapport.controle(nom, "indisponible", "moteur schematron : %s" % str(e)[:100])
            continue
        avant = len(rapport.constats)
        _traduire_svrl(svrl, rapport, nom)
        nb = sum(1 for c in rapport.constats[avant:] if c["gravite"] == "erreur")
        rapport.controle(nom, "erreur" if nb else "ok", "%d erreur(s)" % nb if nb else "")


def _controle_coherence(racine, famille, rapport):
    try:
        f = coherence.normaliser(racine, famille)
        anomalies = coherence.controler(f)
    except Exception as e:  # noqa : données inattendues : ne jamais planter
        rapport.controle("Cohérence métier", "indisponible", str(e)[:100])
        return
    deja = {c["code"] for c in rapport.constats}
    n = 0
    for code, grav, champ, cause, corr, equiv in anomalies:
        if any(e in deja for e in equiv):
            continue
        rapport.ajouter(code, grav, cause, corr, champ=champ, source="Cohérence métier")
        n += 1
    rapport.controle("Cohérence métier", "erreur" if any(c["controle"] == "Cohérence métier" and c["gravite"] == "erreur" for c in rapport.constats) else "ok",
                     "%d point(s)" % n if n else "")


def _xmp(pdf):
    try:
        md = pdf.Root.get("/Metadata")
        return ET.fromstring(md.read_bytes()) if md is not None else None
    except Exception:
        return None


def _xmp_valeur(xmp, ns_fin, nom):
    """Cherche un attribut ou élément XMP par nom local (peu importe le préfixe) avec l'espace de noms terminé par ns_fin."""
    if xmp is None:
        return None
    for e in xmp.iter():
        for k, v in e.attrib.items():
            if k.endswith("}" + nom) and ns_fin in k:
                return v
        if isinstance(e.tag, str) and e.tag.endswith("}" + nom) and ns_fin in e.tag:
            return (e.text or "").strip()
    return None


def _extraire_pdf(octets, rapport):
    """Retourne (xml_octets, niveau_xmp) ou (None, None)."""
    import pikepdf
    try:
        pdf = pikepdf.open(io.BytesIO(octets))
    except Exception as e:
        rapport.ajouter("PDF-001", "erreur", "Le fichier n'est pas un PDF lisible (%s)." % type(e).__name__,
                        "Régénérez le PDF depuis votre logiciel de facturation ; le fichier est peut-être tronqué ou corrompu.", source="Lecture du PDF")
        rapport.controle("Lecture du PDF", "erreur")
        return None, None, None
    rapport.controle("Lecture du PDF", "ok")
    xml = None
    nom_pj = None
    try:
        for nom, spec in pdf.attachments.items():
            if nom.lower() in NOMS_XML_FACTURX or nom.lower().endswith(".xml"):
                if xml is None or nom.lower() in NOMS_XML_FACTURX:
                    xml, nom_pj = spec.get_file().read_bytes(), nom
    except Exception:
        pass
    if xml is None:
        rapport.ajouter("PDF-002", "erreur", "Aucune facture XML n'est jointe au PDF : ce n'est pas un Factur-X (PDF simple ou pièce jointe absente).",
                        "Générez le PDF avec un outil Factur-X (le XML « factur-x.xml » doit être incorporé dans le PDF/A-3).", source="Pièce jointe XML")
        rapport.controle("Pièce jointe XML", "erreur")
        return None, None, pdf
    rapport.controle("Pièce jointe XML", "ok", nom_pj)
    if nom_pj.lower() == "xrechnung.xml":
        rapport.pj_xrechnung = True  # contrôlé après la détection du profil
    elif nom_pj.lower() != "factur-x.xml":
        rapport.ajouter("PDF-003", "erreur", "La pièce jointe s'appelle « %s » ; Factur-X impose « factur-x.xml »." % nom_pj,
                        "Renommez la pièce jointe en « factur-x.xml » (« zugferd-invoice.xml » est l'ancien nom ZUGFeRD 2.0/2.1).", source="Pièce jointe XML")
    # relation AF et type MIME
    try:
        spec = None
        for nom, s in pdf.attachments.items():
            if nom == nom_pj:
                spec = s
        obj = spec.obj if spec is not None else None
        rel = str(obj.get("/AFRelationship", "")) if obj is not None else ""
        if rel not in ("/Data", "/Source", "/Alternative"):
            rapport.ajouter("PDF-004", "erreur", "La relation de la pièce jointe (AFRelationship) est absente ou invalide (« %s »)." % (rel or "absente"),
                            "Définissez AFRelationship à /Data (ou /Alternative / /Source) ; /Data est le plus courant en Factur-X.", source="Pièce jointe XML")
        if "/AF" not in pdf.Root:
            rapport.ajouter("PDF-005", "erreur", "Le catalogue du PDF ne contient pas de tableau /AF (fichiers associés), requis par PDF/A-3.",
                            "Générez le PDF avec une bibliothèque Factur-X à jour qui référence la pièce jointe dans /AF.", source="Pièce jointe XML")
        mime = str(obj["/EF"]["/F"].get("/Subtype", "")) if obj is not None and "/EF" in obj else ""
        if mime and mime not in ("/text#2Fxml", "/text/xml", "/application#2Fxml", "/application/xml"):
            rapport.ajouter("PDF-006", "avertissement", "Le type MIME de la pièce jointe est « %s » au lieu de text/xml." % mime, "Définissez le sous-type MIME text/xml.", source="Pièce jointe XML")
    except Exception:
        pass
    # XMP
    xmp = _xmp(pdf)
    if xmp is None:
        rapport.ajouter("PDF-010", "erreur", "Le PDF n'a pas de métadonnées XMP : PDF/A-3 et Factur-X en exigent.", "Ajoutez les métadonnées XMP (identification PDF/A et extension Factur-X).", source="Métadonnées XMP")
        niveau = None
    else:
        part = _xmp_valeur(xmp, "pdfa/ns/id", "part")
        if part != "3":
            rapport.ajouter("PDF-011", "erreur", "Le PDF ne se déclare pas PDF/A-3 (pdfaid:part = %s)." % (part or "absent"),
                            "Un Factur-X doit être un PDF/A-3 (niveau B, U ou A) : convertissez le PDF avant d'incorporer le XML.", source="Métadonnées XMP")
        niveau = _xmp_valeur(xmp, "factur-x", "ConformanceLevel") or _xmp_valeur(xmp, "zugferd", "ConformanceLevel")
        if niveau is None:
            rapport.ajouter("PDF-012", "avertissement", "Les métadonnées XMP ne contiennent pas l'extension Factur-X (fx:ConformanceLevel, fx:DocumentFileName…).",
                            "Ajoutez le schéma d'extension Factur-X dans le XMP : les récepteurs stricts s'en servent pour identifier le profil.", source="Métadonnées XMP")
        else:
            nomxmp = _xmp_valeur(xmp, "factur-x", "DocumentFileName")
            if nomxmp and nomxmp.lower() != nom_pj.lower():
                rapport.ajouter("PDF-013", "erreur", "fx:DocumentFileName (« %s ») ne correspond pas à la pièce jointe (« %s »)." % (nomxmp, nom_pj),
                                "Alignez fx:DocumentFileName sur le nom réel de la pièce jointe.", source="Métadonnées XMP")
    rapport.controle("Métadonnées XMP", "erreur" if any(c["controle"] == "Métadonnées XMP" and c["gravite"] == "erreur" for c in rapport.constats) else "ok")
    return xml, (XMP_NIVEAUX.get((niveau or "").upper().strip()) if niveau else None), pdf


def _controle_pdfa(octets, rapport):
    fd, chemin = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(octets)
        regles, err = briques.lancer_verapdf(chemin)
    finally:
        try:
            os.unlink(chemin)
        except OSError:
            pass
    if regles is None:
        rapport.controle("PDF/A-3 (veraPDF)", "indisponible", err)
        return
    if not regles:
        rapport.controle("PDF/A-3 (veraPDF)", "ok")
        return
    for r in regles[:20]:
        rapport.ajouter("PDFA-%s-%s" % (r["clause"], r["test"]), "erreur",
                        "Non-conformité PDF/A-3 (ISO 19005-3, clause %s, test %s), %d occurrence(s). Texte officiel (anglais) : « %s »" % (r["clause"], r["test"], r["occurrences"], r["description"][:260]),
                        "Régénérez le PDF en PDF/A-3 (polices incorporées, profil de couleur, métadonnées XMP) avec votre outil de facturation ou un convertisseur PDF/A ; la clause indiquée précise le point à corriger.",
                        source="PDF/A-3 (veraPDF)")
    rapport.controle("PDF/A-3 (veraPDF)", "erreur", "%d règle(s) en échec" % len(regles))


def valider(octets, nom="facture"):
    t0 = time.time()
    r = Rapport(os.path.basename(nom)[:120], len(octets))
    if len(octets) == 0:
        r.ajouter("FICHIER-001", "erreur", "Le fichier est vide.", "Déposez un fichier PDF Factur-X ou un XML CII/UBL.", source="Fichier")
        return r.en_dict(time.time() - t0)
    if len(octets) > TAILLE_MAX:
        r.ajouter("FICHIER-002", "erreur", "Le fichier dépasse la taille maximale (%d Mo)." % (TAILLE_MAX // (1024 * 1024)), "Réduisez le PDF (images) ou validez le XML seul.", source="Fichier")
        return r.en_dict(time.time() - t0)
    xml, niveau_xmp, est_pdf = octets, None, False
    if octets[:5] == b"%PDF-":
        est_pdf = True
        r.format = "Factur-X (PDF/A-3 + XML)"
        xml, niveau_xmp, _pdf = _extraire_pdf(octets, r)
        if _pdf is not None:
            _controle_pdfa(octets, r)
        if xml is None:
            return r.en_dict(time.time() - t0)
    # XML
    if re.search(rb"<!DOCTYPE|<!ENTITY", xml, re.I):
        r.ajouter("XML-004", "erreur", "Le XML contient une déclaration DOCTYPE/ENTITY, interdite dans une facture électronique (et refusée par sécurité).",
                  "Supprimez la déclaration DOCTYPE : une facture Factur-X, CII ou UBL n'en contient jamais.", source="Lecture du XML")
        r.controle("Lecture du XML", "erreur")
        return r.en_dict(time.time() - t0)
    try:
        racine = ET.fromstring(xml, ET.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))
    except ET.XMLSyntaxError as e:
        r.ajouter("XML-001", "erreur", "Le XML est mal formé : %s (ligne %s)." % (re.sub(r"\s*\(<[^>]*>, line \d+\)", "", str(e))[:100], getattr(e, "lineno", "?")),
                  "Corrigez la syntaxe XML (balise non fermée, caractère interdit, encodage). Ouvrez le fichier dans un éditeur XML.", source="Lecture du XML")
        r.controle("Lecture du XML", "erreur")
        return r.en_dict(time.time() - t0)
    _dt = racine.getroottree().docinfo
    if _dt.doctype or _dt.internalDTD is not None:  # filet : DOCTYPE non vu par la recherche d'octets (encodage inhabituel)
        r.ajouter("XML-004", "erreur", "Le XML contient une déclaration DOCTYPE/ENTITY, interdite dans une facture électronique (et refusée par sécurité).",
                  "Supprimez la déclaration DOCTYPE : une facture Factur-X, CII ou UBL n'en contient jamais.", source="Lecture du XML")
        r.controle("Lecture du XML", "erreur")
        return r.en_dict(time.time() - t0)
    r.controle("Lecture du XML", "ok")
    famille, profil, indice = detecter_profil(racine)
    if famille is None:
        r.ajouter("XML-002", "erreur", "Le XML n'est ni une facture CII (CrossIndustryInvoice) ni UBL (Invoice / CreditNote) : élément racine « %s »." % _local(racine),
                  "Vérifiez que vous déposez bien une facture électronique et non un autre document (commande, avis d'expédition…).", source="Détection du format")
        r.controle("Détection du format", "erreur")
        return r.en_dict(time.time() - t0)
    if famille == "ZUGFERD1":
        r.ajouter("XML-003", "erreur", "ZUGFeRD 1.0 (CrossIndustryDocument) n'est pas pris en charge et n'est pas accepté par les plateformes françaises.",
                  "Régénérez la facture en Factur-X / ZUGFeRD 2.x (profil BASIC, EN 16931 ou EXTENDED).", source="Détection du format")
        r.controle("Détection du format", "erreur")
        return r.en_dict(time.time() - t0)
    r.indice = indice
    if famille == "CII" and profil is None:
        r.ajouter("BR-01", "erreur", *catalogue.REGLES["BR-01"][1:], champ="BT-24", source="Détection du format")
        profil = "inconnu"
    if profil == "inconnu":
        r.ajouter("PROFIL-002", "avertissement", "L'identifiant de profil (BT-24) « %s » n'est pas reconnu ; la facture est contrôlée comme EN 16931." % indice,
                  "Utilisez un identifiant officiel : urn:factur-x.eu:1p0:basic, urn:cen.eu:en16931:2017, urn:factur-x.eu:1p0:extended…", champ="BT-24", source="Détection du format")
    if not est_pdf:
        r.format = {"CII": "CII (XML UN/CEFACT)", "UBL": "UBL 2.1 (%s)" % _local(racine)}[famille]
    r.profil = PROFILS[profil][0] if profil in PROFILS else "EN 16931 (par défaut)"
    if getattr(r, "pj_xrechnung", False) and profil != "xrechnung":
        r.ajouter("PDF-003", "erreur", "La pièce jointe s'appelle « xrechnung.xml », nom réservé au profil XRECHNUNG, alors que la facture déclare le profil %s." % r.profil,
                  "Renommez la pièce jointe en « factur-x.xml » ou déclarez le profil XRECHNUNG (BT-24).", source="Pièce jointe XML")
    if famille == "CII" and est_pdf and niveau_xmp and profil in PROFILS and niveau_xmp != profil:
        r.ajouter("PROFIL-001", "erreur", "Le profil déclaré dans le XMP (%s) diffère de celui du XML (%s)." % (PROFILS[niveau_xmp][0], PROFILS[profil][0]),
                  "Alignez fx:ConformanceLevel (XMP) et BT-24 (XML) sur le même profil.", champ="BT-24", source="Détection du format")
    r.controle("Détection du format", "ok", "%s, profil %s" % (r.format, r.profil))
    xml = ET.tostring(racine, encoding="utf-8")  # XML re-sérialisé (UTF-8, sans DTD) : seul ce flux est transmis à Saxon
    _controle_xsd(xml, racine, famille, profil, r)
    _controle_schematron(xml, famille, profil, r)
    _controle_coherence(racine, famille, r)
    # tri : erreurs d'abord
    ordre = {"erreur": 0, "avertissement": 1, "info": 2}
    r.constats.sort(key=lambda c: ordre.get(c["gravite"], 3))
    return r.en_dict(time.time() - t0)
