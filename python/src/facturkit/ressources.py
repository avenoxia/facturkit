"""Composants officiels externes (non inclus dans le paquet) : Java, veraPDF, configuration KoSIT, règles Peppol, CII2UBL, schematrons CEN.
Emplacement : variable FACTURKIT_RESSOURCES (défaut ~/.local/share/facturkit)."""
import hashlib, os, shutil
from pathlib import Path

ATTENDUS = {  # fichier -> rôle
    "facturx-1.10": "Artefacts externes Factur-X 1.10 (D25A-1)",
    "br-fr": "Règles françaises BR-FR FNFE-MPE (facultatives)",
    "configuration.zip": "Configuration KoSIT XRechnung (schémas UBL/CII, règles CEN et XRechnung)",
    "cii2ubl.jar": "Conversion CII vers UBL (phax/en16931-cii2ubl)",
    "peppol/CEN-EN16931-UBL.xsl": "Règles CEN EN 16931 compilées (Peppol)",
    "peppol/PEPPOL-EN16931-UBL.xsl": "Règles OpenPeppol BIS Billing 3",
    "briques/cen-cii": "Schematrons CEN EN 16931 CII (moteur Factur-X)",
    "briques/cen-ubl": "Schematrons CEN EN 16931 UBL (moteur Factur-X)",
}


def dossier():
    return Path(os.environ.get("FACTURKIT_RESSOURCES", Path.home() / ".local/share/facturkit")).expanduser()


def java():
    v = os.environ.get("FACTURKIT_JAVA")
    if v:
        return Path(v)
    if os.environ.get("JAVA_HOME"):
        return Path(os.environ["JAVA_HOME"]) / "bin/java"
    w = shutil.which("java")
    return Path(w) if w else Path("java")


def file_java(command):
    """Utilise la file commune si elle est installée sur cet hôte."""
    wrapper = Path(os.environ["FACTURKIT_JAVA_WRAPPER"]) if os.environ.get("FACTURKIT_JAVA_WRAPPER") else None
    return [str(wrapper), *command] if wrapper and wrapper.is_file() else command


def configurer_verapdf():
    """Préserve le moteur synchronisé : le programme externe prend la file."""
    from ._moteur import briques
    wrapper = Path(os.environ["FACTURKIT_VERAPDF_WRAPPER"]) if os.environ.get("FACTURKIT_VERAPDF_WRAPPER") else None
    executable = briques.verapdf()
    if wrapper and wrapper.is_file() and executable and executable != str(wrapper):
        os.environ["HPLUS_VERAPDF_REEL"] = executable
        os.environ["VERAPDF"] = str(wrapper)


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def etat():
    d = dossier()
    out = []
    for nom, role in ATTENDUS.items():
        p = d / nom
        out.append({"composant": nom, "role": role, "present": p.exists(), "sha256": _sha(p) if p.is_file() else None})
    j = java()
    out.append({"composant": "java", "role": "Java 11+ (veraPDF, CII2UBL)", "present": j.exists() or bool(shutil.which(str(j))), "sha256": None})
    vp = os.environ.get("VERAPDF")
    out.append({"composant": "verapdf", "role": "Contrôle PDF/A-3 (veraPDF)", "present": bool(vp and Path(vp).exists()), "sha256": None})
    return out


def installer(depuis, sommes=None):
    """Copie les composants depuis un dossier local (aucun téléchargement). Si `sommes` (fichier SHA256SUMS) est donné, chaque fichier listé est vérifié."""
    depuis, d = Path(depuis), dossier()
    attendu = {}
    if sommes:
        for ligne in Path(sommes).read_text().splitlines():
            if ligne.strip():
                h, n = ligne.split(maxsplit=1)
                attendu[n.strip().lstrip("*")] = h
    copies = []
    for nom in ATTENDUS:
        src = depuis / nom
        if not src.exists():
            continue
        if src.is_file() and nom in attendu and _sha(src) != attendu[nom]:
            raise ValueError(f"empreinte SHA-256 différente pour {nom}")
        dst = d / nom
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
        copies.append(nom)
    return copies
