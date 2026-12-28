"""Composants officiels externes (non inclus dans le paquet) : Java, veraPDF, configuration KoSIT, règles Peppol, CII2UBL, schematrons CEN.
Emplacement : variable FACTURKIT_RESSOURCES (défaut ~/.local/share/facturkit)."""
import hashlib, io, os, shutil, tempfile, urllib.request, zipfile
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


CEN = "https://github.com/ConnectingEurope/eInvoicing-EN16931/releases/download/validation-1.3.17/"
TELECHARGEABLES = {  # version fixe, empreintes publiées par l'éditeur (CEN : EUPL 1.2 ; KoSIT : Apache 2.0)
    "briques/cen-cii": ("en16931-cii-1.3.17.zip", "e5f3235824b6b38454b1d54cf3f14e01efb5b33971fbefc4e64997d0ef619e89", "xslt/EN16931-CII-validation.xslt"),
    "briques/cen-ubl": ("en16931-ubl-1.3.17.zip", "bf02a0e3f6cbe692a4a28e70be7bdcaded5612b4169b543e13d6cb4f33c29e92", "xslt/EN16931-UBL-validation.xslt"),
    "configuration.zip": ("xrechnung-3.0.2-validator-configuration-2026-08-31.zip", "2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8", None),
}
KOSIT = "https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/download/v2026-08-31/"


def telecharger(ouvrir=urllib.request.urlopen):
    """Télécharge les règles EN 16931 (CEN) et XRechnung (KoSIT), seulement sur demande. L'empreinte est vérifiée avant toute écriture ; aucun document n'est envoyé."""
    faits = []
    for nom, (fichier, empreinte, temoin) in TELECHARGEABLES.items():
        dst = dossier() / nom
        if (dst / temoin if temoin else dst).is_file():
            continue
        try:
            with ouvrir(urllib.request.Request((CEN if temoin else KOSIT) + fichier, headers={"User-Agent": "facturkit"}), timeout=60) as r:
                octets = r.read(20_000_001)
        except OSError as e:
            raise ConnectionError(f"{fichier} : téléchargement impossible / download failed ({e})") from e
        if hashlib.sha256(octets).hexdigest() != empreinte:
            raise ValueError(f"{fichier} : empreinte SHA-256 différente, rien n'est installé / checksum mismatch, nothing installed")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not temoin:
            provisoire = dst.with_suffix(".partiel")
            provisoire.write_bytes(octets)
            os.replace(provisoire, dst)
            faits.append(nom)
            continue
        with tempfile.TemporaryDirectory(dir=dst.parent) as tmp, zipfile.ZipFile(io.BytesIO(octets)) as z:
            for i in z.infolist():
                n = i.filename.replace("\\", "/")
                if not i.is_dir() and n.startswith(("xslt/", "LICENSE", "README")) and ".." not in n.split("/"):
                    c = Path(tmp) / "x" / n
                    c.parent.mkdir(parents=True, exist_ok=True)
                    c.write_bytes(z.read(i))
            if not (Path(tmp) / "x" / temoin).is_file():
                raise ValueError(f"{fichier} : contenu inattendu / unexpected content")
            shutil.copytree(Path(tmp) / "x", dst, dirs_exist_ok=True)
        faits.append(nom)
    return faits
