"""API unique : valider(octets, langue) -> rapport normalisé, quel que soit le format.
Aiguillage : PDF, CII et UBL EN 16931 -> moteur P31 ; XRechnung (CII/UBL) et Peppol BIS Billing 3 -> règles KoSIT/OpenPeppol."""
import atexit, hashlib, os, shutil, tempfile, threading, time
from pathlib import Path
from zipfile import ZipFile

from . import messages, ressources
from ._moteur import moteur, MENTION
from . import _international as inter

LANGUES = ("fr", "en", "de")
# Matrice déclarée ; l'état « validé » renvoie au test qui le prouve (tests/test_facturkit.py).
PROFILS = [
    {"format": "Factur-X / ZUGFeRD 2.x PDF (MINIMUM à EXTENDED)", "etat": "validé", "preuve": "corpus FeRD 2.6 : 65/65 conformes"},
    {"format": "ZUGFeRD 2.x profil XRECHNUNG (PDF)", "etat": "validé", "preuve": "corpus FeRD XR01-XR04"},
    {"format": "XRechnung 3.0 UBL et CII", "etat": "validé", "preuve": "références officielles KoSIT, verdicts identiques à KoSIT"},
    {"format": "Peppol BIS Billing 3.0 UBL", "etat": "validé", "preuve": "exemples officiels OpenPeppol"},
    {"format": "EN 16931 CII / UBL hors profils nationaux", "etat": "validé", "preuve": "schematrons CEN officiels (moteur P31, 56 tests)"},
    {"format": "Conversion CII vers UBL (XRechnung)", "etat": "validé", "preuve": "sortie revalidée XRechnung UBL"},
    {"format": "Factur-X 1.0 France (réforme 2026-2027), CIUS nationales hors DE", "etat": "partiel", "preuve": "contrôle BR-FR FNFE-MPE v1.4.0.04 disponible sur demande avec artefacts externes"},
    {"format": "ZUGFeRD 1.0", "etat": "non pris en charge", "preuve": "refusé avec message XML-003"},
    {"format": "Peppol CII, autres pays Peppol (règles nationales)", "etat": "préparé", "preuve": "non testé"},
]
_verrou, _config = threading.Lock(), None


def _cache_config():
    """Dossier de cache persistant (partagé entre processus) : FACTURKIT_CACHE, sinon XDG_CACHE_HOME ou ~/.cache."""
    base = os.environ.get("FACTURKIT_CACHE") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache"), "facturkit")
    return Path(base)


def _extraire(z, parent):
    """Extrait z dans un dossier temporaire de « parent », supprimé en cas d'erreur. Renvoie le dossier."""
    d = Path(tempfile.mkdtemp(prefix=".extraction-", dir=parent))
    try:
        with ZipFile(z) as f:
            f.extractall(d)
        return d
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise


def _configuration():
    """Configuration KoSIT extraite UNE seule fois par version (empreinte du zip), dans un cache persistant.
    Avant le 16/12/2026, chaque processus extrayait 5,7 Mo dans un mkdtemp jamais supprimé (fuite)."""
    global _config
    with _verrou:
        if _config is not None and _config.exists():
            return _config
        z = ressources.dossier() / "configuration.zip"
        if not z.exists():
            return None
        st = z.stat()
        cle = hashlib.sha256(f"{z.resolve()}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]
        try:
            cache = _cache_config()
            cache.mkdir(parents=True, exist_ok=True)
            final = cache / f"configuration-{cle}"
            for orphelin in cache.glob(".extraction-*"):  # extraction interrompue (arrêt brutal) depuis > 1 h
                try:
                    if time.time() - orphelin.stat().st_mtime > 3600:
                        shutil.rmtree(orphelin, ignore_errors=True)
                except OSError:
                    pass
            if not final.is_dir():
                tmp = _extraire(z, cache)
                try:
                    os.rename(tmp, final)  # atomique ; si un autre processus a gagné la course, on garde le sien
                except OSError:
                    shutil.rmtree(tmp, ignore_errors=True)
                    if not final.is_dir():
                        raise
            _config = final
        except OSError:
            # Cache non inscriptible : extraction privée, supprimée à la sortie du processus.
            d = _extraire(z, None)
            atexit.register(shutil.rmtree, d, True)
            _config = d
        return _config


def _depuis_p31(r, langue):
    v = {"conforme": "valide", "non_conforme": "invalide", "incoherences": "invalide"}.get(r["verdict"], "non_verifiable")
    constats = [{"code": c["code"], "gravite": c["gravite"], "message": messages.message(c["code"], langue, c["cause"], c.get("message_officiel", "")),
                 "correction": c["correction"] if langue == "fr" else "", "champ": c.get("champ", ""), "emplacement": c.get("emplacement", ""),
                 "detail_source": c.get("message_officiel", "")} for c in r["constats"]]
    return {"moteur": "p31", "format": r.get("format"), "profil": r.get("profil"), "verdict": v, "verdict_moteur": r["verdict"],
            "controles": r.get("controles", []), "constats": constats}


def _depuis_inter(r, langue):
    constats = [{"code": c["regle"], "gravite": c["gravite"], "message": c["explication"], "correction": "", "champ": "",
                 "emplacement": c["xpath"], "detail_source": c.get("detail_source", "")} for c in r["constats"]]
    return {"moteur": "kosit-openpeppol", "format": r["format"], "profil": r["profil"], "verdict": r["verdict"],
            "verdict_moteur": r["verdict"], "controles": [], "constats": constats}


def valider(octets, langue="fr", nom="facture", *, france=False):
    rap = _valider_technique(octets, langue, nom)
    if france:
        from .france import appliquer
        rap = _final(appliquer(octets, rap), langue)
    return rap


def _valider_technique(octets, langue="fr", nom="facture"):
    if langue not in LANGUES:
        raise ValueError("langue : fr, en ou de")
    if not octets.startswith(b"%PDF-"):
        try:
            racine = inter.read_xml(octets)
            genre, _ = inter.detect(racine)
        except Exception:
            genre = None
        if genre in ("xrechnung-cii", "xrechnung-ubl", "peppol-bis-ubl"):
            cfg = _configuration()
            if cfg is None:
                rap = {"moteur": "kosit-openpeppol", "format": genre, "profil": None, "verdict": "non_verifiable", "verdict_moteur": "non_verifiable",
                       "controles": [{"nom": "configuration KoSIT", "statut": "indisponible", "detail": "facturkit ressources installer"}], "constats": []}
            else:
                rap = _depuis_inter(inter.validate(octets, cfg, langue), langue)
            return _final(rap, langue)
    return _final(_depuis_p31(moteur.valider(octets, nom), langue), langue)


def _final(rap, langue):
    rap["verdict_libelle"] = messages.VERDICTS[langue][rap["verdict"]]
    rap["langue"] = langue
    rap["mention"] = messages.MENTIONS.get(langue, MENTION)
    from . import __version__
    rap["version"] = __version__
    return rap
