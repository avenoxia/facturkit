# Fichier synchronisé depuis /home/ubuntu/prod-1214/b-facturation/facturation.py (synchroniser.py) : ne pas modifier ici.
"""Validation XRechnung with KoSIT rule artifacts and the existing PDF engine."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from . import ressources
ROOT = Path(__file__).resolve().parent
JAVA = ressources.java()
VENDOR = ressources.dossier()
XR = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
BIS = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
CII = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
UBL = "urn:oasis:names:specification:ubl:schema:xsd:"
CBC = UBL + "CommonBasicComponents-2"
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
from lxml import etree
from ._moteur import briques, moteur

TEXT = {
    "fr": {"xml": "Le document XML est illisible ou contient une déclaration interdite.",
           "format": "Vérifiez le format et l’identifiant du profil de la facture.",
           "schema": "La structure ne respecte pas le schéma XML correspondant.",
           "rule": "Corrigez la donnée située à l’emplacement indiqué par la règle.",
           "BR-02": "Indiquez le numéro de facture (BT-1).",
           "BR-03": "Indiquez la date d’émission de la facture (BT-2).",
           "BR-DE-15": "Indiquez la référence de l’acheteur (BT-10)."},
    "de": {"xml": "Das XML-Dokument ist unlesbar oder enthält eine unzulässige Deklaration.",
           "format": "Prüfen Sie das Format und die Profilkennung der Rechnung.",
           "schema": "Die Struktur entspricht nicht dem zugehörigen XML-Schema.",
           "rule": "Korrigieren Sie die Angabe an der in der Regel genannten Position.",
           "BR-02": "Geben Sie die Rechnungsnummer (BT-1) an.",
           "BR-03": "Geben Sie das Ausstellungsdatum der Rechnung (BT-2) an.",
           "BR-DE-15": "Geben Sie die Käuferreferenz (BT-10) an."},
    "en": {"xml": "The XML document is unreadable or contains a forbidden declaration.",
           "format": "Check the invoice format and profile identifier.",
           "schema": "The document structure violates the corresponding XML schema.",
           "rule": "Correct the data at the location specified by this rule.",
           "BR-02": "Supply the invoice number (BT-1).",
           "BR-03": "Supply the invoice issue date (BT-2).",
           "BR-DE-15": "Supply the buyer reference (BT-10)."},
}


def read_xml(data):
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    root = etree.fromstring(data, parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD")
    return root


def detect(root):
    tag = etree.QName(root)
    if tag.namespace == CII and tag.localname == "CrossIndustryInvoice":
        value = root.xpath("string(./*[local-name()='ExchangedDocumentContext']"
                           "/*[local-name()='GuidelineSpecifiedDocumentContextParameter']/*[local-name()='ID'])")
        return ("xrechnung-cii" if value == XR else "cii", value)
    if (tag.localname in ("Invoice", "CreditNote") and
            tag.namespace == UBL + tag.localname + "-2"):
        value = root.findtext(f"{{{CBC}}}CustomizationID", "").strip()
        if value == XR or value.startswith(XR + "#"):
            return "xrechnung-ubl", value
        return ("peppol-bis-ubl" if value == BIS else "ubl", value)
    return "inconnu", ""


def finding(code, xpath, language, category="rule", detail="", severity="erreur"):
    texts = TEXT[language]
    return {"regle": code, "xpath": xpath, "explication": texts.get(code, texts[category]),
            "detail_source": detail, "gravite": severity}


@lru_cache(maxsize=3)
def schema(path):
    return etree.XMLSchema(etree.parse(str(path), etree.XMLParser(no_network=True)))


def validate_rules(root, data, xsd, stylesheets, language):
    syntax = schema(xsd)
    if not syntax.validate(root):
        return [finding("XSD", item.path or "/", language, "schema", item.message)
                for item in syntax.error_log][:30]
    output = []
    for stylesheet in stylesheets:
        report = read_xml(briques.transformer(str(stylesheet), data).encode())
        for item in report.iter(SVRL + "failed-assert"):
            flag = item.get("flag", "").casefold()
            severity = "avertissement" if flag in {"warning", "info", "information"} else "erreur"
            detail = " ".join("".join(item.itertext()).split())
            output.append(finding(item.get("id", "SCHEMATRON"), item.get("location", "/"),
                                  language, detail=detail, severity=severity))
    return output


def ubl_schema(root, config):
    tag = etree.QName(root).localname
    return config / f"resources/ubl/2.1/xsd/maindoc/UBL-{tag}-2.1.xsd"


def xrechnung(root, data, config, language):
    family = "CII" if root.tag.startswith("{" + CII + "}") else "UBL"
    if family == "CII":
        xsd = config / "resources/cii/16b/xsd/CrossIndustryInvoice_100pD16B.xsd"
        cen = config / "resources/cii/16b/xsl/EN16931-CII-validation.xsl"
    else:
        xsd = ubl_schema(root, config)
        cen = config / "resources/ubl/2.1/xsl/EN16931-UBL-validation.xsl"
    xr = config / f"resources/xrechnung/3.0.2/xsl/XRechnung-{family}-validation.xsl"
    return validate_rules(root, data, xsd, (cen, xr), language)


def peppol(root, data, config, language):
    rules = VENDOR / "peppol"
    stylesheets = (rules / "CEN-EN16931-UBL.xsl", rules / "PEPPOL-EN16931-UBL.xsl")
    return validate_rules(root, data, ubl_schema(root, config), stylesheets, language)


def validate(data, config, language="fr"):
    if not data or len(data) > 5 * 1024 * 1024:
        return {"format": "inconnu", "verdict": "invalide",
                "constats": [finding("ENTREE", "/", language, "format")]}
    if data.startswith(b"%PDF-"):
        result = moteur.valider(data, "document.pdf")
        verdict = {"conforme": "valide", "non_verifiable": "non_verifiable"}.get(result["verdict"], "invalide")
        return {"format": "zugferd-pdf", "profil": result["profil"], "verdict": verdict,
                "constats": [finding(item["code"], item["emplacement"] or "/", language,
                                     detail=item["cause"], severity=item["gravite"]) for item in result["constats"]],
                "controles": result["controles"]}
    try:
        root = read_xml(data)
    except (ValueError, etree.XMLSyntaxError):
        return {"format": "inconnu", "verdict": "invalide",
                "constats": [finding("XML", "/", language, "xml")]}
    kind, profile = detect(root)
    if kind == "peppol-bis-ubl" or (profile == XR and kind.startswith("xrechnung")):
        validator = peppol if kind == "peppol-bis-ubl" else xrechnung
        items = validator(root, etree.tostring(root, encoding="utf-8"), config, language)
        verdict = "invalide" if any(item["gravite"] == "erreur" for item in items) else "valide"
    else:
        verdict = "non_verifiable"
        items = [finding("PROFIL", "/", language, "format")]
    return {"format": kind, "profil": profile, "verdict": verdict, "constats": items}


def convert(files, output):
    if not files or any(detect(read_xml(path.read_bytes())) != ("xrechnung-cii", XR) for path in files):
        raise ValueError("Le lot doit contenir des factures XRechnung CII EN 16931.")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="conversion-", dir=output) as temp:
        command = [
            str(JAVA), "-Xmx384m", "-XX:ActiveProcessorCount=1", "-jar", str(VENDOR / "cii2ubl.jar"),
            "--mode", "AUTOMATIC", "--ubl-customizationid", XR,
            "--ubl-profileid", "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0",
            "--ubl-defaultorderrefid", "-", "--target", temp, "--output-suffix", "_ubl",
            *map(str, files),
        ]
        run = subprocess.run(ressources.file_java(command), capture_output=True, timeout=120)
        converted = sorted(Path(temp).glob("*.xml"))
        if run.returncode or len(converted) != len(files):
            raise RuntimeError("CII2UBL n’a pas produit le lot complet.")
        output_paths = []
        for path in converted:
            destination = output / path.name
            content = path.read_bytes()
            if destination.exists() and destination.read_bytes() != content:
                raise FileExistsError(destination)
            output_paths.append((destination, content))
        for destination, content in output_paths:
            if not destination.exists():
                with destination.open("xb") as handle:
                    handle.write(content)
        return [destination for destination, _ in output_paths]


def config_in(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with ZipFile(VENDOR / "configuration.zip") as zipped:
        zipped.extractall(folder)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--langue", choices=TEXT, default="fr")
    sub = parser.add_subparsers(dest="action", required=True)
    verify = sub.add_parser("verifier")
    verify.add_argument("fichier", type=Path)
    generation = sub.add_parser("convertir")
    generation.add_argument("sortie", type=Path)
    generation.add_argument("fichiers", type=Path, nargs="+")
    args = parser.parse_args()
    if args.action == "verifier":
        with tempfile.TemporaryDirectory(dir=ROOT.parent / "tmp", prefix="b-config-") as directory:
            result = validate(args.fichier.read_bytes(), config_in(Path(directory)), args.langue)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["verdict"] == "valide" else 1
    print(json.dumps([str(path) for path in convert(args.fichiers, args.sortie)], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
