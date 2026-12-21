"""Localisation et exécution des briques externes (programmes séparés, téléchargés par scripts/installer_briques.py).

- Schémas XSD et schematrons Factur-X : paquet PyPI « factur-x » (BSD) installé dans l'environnement.
- Schematrons EN 16931 CII/UBL du CEN (EUPL-1.2) : dossier briques/cen-cii, briques/cen-ubl (non redistribués).
- veraPDF (GPL-3 / MPL-2) : programme Java lancé comme processus séparé.
"""
import os, shutil, subprocess, threading, tempfile
import xml.etree.ElementTree as ET

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def dossier_briques():
    return os.environ.get("VALIDFACTURE_BRIQUES", os.path.join(RACINE, "briques"))


def dossier_facturx():
    try:
        import facturx
    except ImportError:
        return None
    d = os.path.join(os.path.dirname(facturx.__file__), "xsd_and_schematron")
    return d if os.path.isdir(d) else None


def xslt_cen(fmt):
    p = os.path.join(dossier_briques(), "cen-" + fmt.lower(), "xslt", "EN16931-%s-validation.xslt" % fmt.upper())
    return p if os.path.exists(p) else None


def verapdf():
    """Chemin de l'exécutable veraPDF, ou None."""
    v = os.environ.get("VERAPDF")
    cands = [v] if v else []
    cands.append(os.path.join(dossier_briques(), "verapdf", "verapdf"))
    cands.append(shutil.which("verapdf"))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


_lock = threading.Lock()
_proc = None
_cache = {}


def transformer(xslt, xml_octets):
    """Applique une feuille XSLT 2.0 (schematron compilé) avec Saxon-HE (paquet saxonche). Retourne le SVRL (texte)."""
    global _proc
    import saxonche
    with _lock:
        if _proc is None:
            _proc = saxonche.PySaxonProcessor(license=False)
        ex = _cache.get(xslt)
        if ex is None:
            ex = _proc.new_xslt30_processor().compile_stylesheet(stylesheet_file=xslt)
            _cache[xslt] = ex
        doc = _proc.parse_xml(xml_text=xml_octets.decode("utf-8", "replace"))
        return ex.transform_to_string(xdm_node=doc)


def lancer_verapdf(chemin_pdf, delai=120):
    """Retourne (regles_en_echec, erreur). regles_en_echec = liste de dict(clause, test, description, occurrences)."""
    exe = verapdf()
    if not exe:
        return None, "veraPDF non installé"
    env = dict(os.environ)
    jdk = os.environ.get("JAVA_HOME")
    if jdk:
        env["PATH"] = os.path.join(jdk, "bin") + os.pathsep + env.get("PATH", "")
    try:
        p = subprocess.run([exe, "--format", "xml", "--flavour", "3b", chemin_pdf], capture_output=True, text=True, timeout=delai, env=env)
    except subprocess.TimeoutExpired:
        return None, "veraPDF : délai dépassé"
    except OSError as e:
        return None, "veraPDF : %s" % e
    if not p.stdout.strip():
        return None, "veraPDF : pas de résultat (%s)" % (p.stderr.strip()[:120] or "code %s" % p.returncode)
    try:
        racine = ET.fromstring(p.stdout)
    except ET.ParseError:
        return None, "veraPDF : sortie illisible"
    regles = []
    for r in racine.iter("rule"):
        if r.get("status") == "failed":
            desc = r.findtext("description") or ""
            regles.append({"clause": r.get("clause", ""), "test": r.get("testNumber", ""), "description": " ".join(desc.split()),
                           "occurrences": int(r.get("failedChecks", "1") or 1)})
    return regles, None
