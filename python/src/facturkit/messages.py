"""Messages anglais et allemands des contrôles propres au moteur (le français vient du moteur lui-même).
Pour les règles officielles (BR-…, schematrons), le texte officiel de la règle est conservé dans `detail_source`."""
EN_DE = {
    "COH-001": ("Line net amount differs from quantity × net price.", "Der Nettobetrag der Position weicht von Menge × Nettopreis ab."),
    "COH-002": ("Line quantity is zero.", "Die Positionsmenge ist null."),
    "COH-003": ("Standard-rated VAT category (S) with a 0 % rate.", "Umsatzsteuerkategorie S (Normalsatz) mit 0 % Steuersatz."),
    "COH-004": ("Sum of line net amounts differs from the declared line total (BT-106).", "Die Summe der Positionsnettobeträge weicht von der angegebenen Summe (BT-106) ab."),
    "COH-005": ("No VAT breakdown for a category/rate used by invoice lines.", "Keine Steueraufschlüsselung für eine in den Positionen verwendete Kategorie/Steuersatz."),
    "COH-006": ("VAT taxable amount (BT-116) differs from the sum of the matching lines.", "Die Bemessungsgrundlage (BT-116) weicht von der Summe der zugehörigen Positionen ab."),
    "COH-007": ("VAT amount (BT-117) differs from taxable amount × rate.", "Der Steuerbetrag (BT-117) weicht von Bemessungsgrundlage × Steuersatz ab."),
    "COH-008": ("Total VAT (BT-110) differs from the sum of the VAT breakdown.", "Die Umsatzsteuer gesamt (BT-110) weicht von der Summe der Aufschlüsselung ab."),
    "COH-009": ("Total with VAT (BT-112) differs from total without VAT plus VAT.", "Der Bruttobetrag (BT-112) weicht von Nettobetrag plus Umsatzsteuer ab."),
    "COH-010": ("Issue date (BT-2) is not a valid date.", "Das Rechnungsdatum (BT-2) ist kein gültiges Datum."),
    "COH-011": ("Due date (BT-9) is not a valid date.", "Das Fälligkeitsdatum (BT-9) ist kein gültiges Datum."),
    "COH-012": ("Due date is before the issue date.", "Das Fälligkeitsdatum liegt vor dem Rechnungsdatum."),
    "COH-013": ("Issue date is more than one month in the future.", "Das Rechnungsdatum liegt mehr als einen Monat in der Zukunft."),
    "COH-014": ("Amount due (BT-115) differs from total with VAT − prepaid + rounding.", "Der fällige Betrag (BT-115) weicht von Brutto − Vorauszahlung + Rundung ab."),
    "COH-015": ("Credit note with a negative amount due (double negative sign).", "Gutschrift mit negativem fälligem Betrag (doppeltes Minuszeichen)."),
    "COH-016": ("Invoice (type 380) with a negative total; use a credit note (381).", "Rechnung (Typ 380) mit negativem Gesamtbetrag; Gutschrift (381) verwenden."),
    "COH-020": ("Amounts use a currency different from the invoice currency.", "Beträge verwenden eine andere Währung als die Rechnungswährung."),
    "COH-030": ("Seller VAT number has an invalid format or check key.", "Die USt-IdNr. des Verkäufers hat ein ungültiges Format oder eine ungültige Prüfziffer."),
    "COH-031": ("VAT number prefix does not match the seller country.", "Das Präfix der USt-IdNr. passt nicht zum Land des Verkäufers."),
    "COH-032": ("SIREN number is invalid (9 digits, Luhn key).", "Die SIREN-Nummer ist ungültig (9 Ziffern, Luhn-Prüfziffer)."),
    "COH-033": ("SIRET number is invalid (14 digits, Luhn key).", "Die SIRET-Nummer ist ungültig (14 Ziffern, Luhn-Prüfziffer)."),
    "COH-034": ("Legal identifier has 14 digits (SIRET) but scheme 0002 (SIREN) is declared.", "Die Kennung hat 14 Ziffern (SIRET), deklariert ist aber Schema 0002 (SIREN)."),
    "COH-040": ("IBAN is invalid (format or mod-97 check).", "Die IBAN ist ungültig (Format oder Modulo-97-Prüfung)."),
    "PDF-001": ("The file is not a readable PDF.", "Die Datei ist kein lesbares PDF."),
    "PDF-002": ("No XML invoice is embedded in the PDF.", "Im PDF ist keine XML-Rechnung eingebettet."),
    "PDF-003": ("The embedded XML has a name not allowed for this profile.", "Die eingebettete XML-Datei hat einen für dieses Profil unzulässigen Namen."),
    "PDF-004": ("The attachment relationship (AFRelationship) is missing or invalid.", "Die Beziehung des Anhangs (AFRelationship) fehlt oder ist ungültig."),
    "PDF-005": ("The PDF catalogue has no /AF array (associated files).", "Der PDF-Katalog enthält kein /AF-Array (zugeordnete Dateien)."),
    "PDF-006": ("The attachment MIME type is not text/xml.", "Der MIME-Typ des Anhangs ist nicht text/xml."),
    "PDF-010": ("The PDF has no XMP metadata.", "Das PDF enthält keine XMP-Metadaten."),
    "PDF-011": ("The PDF does not declare PDF/A-3.", "Das PDF deklariert nicht PDF/A-3."),
    "PDF-012": ("XMP metadata lack the Factur-X extension schema.", "Den XMP-Metadaten fehlt das Factur-X-Erweiterungsschema."),
    "PDF-013": ("fx:DocumentFileName does not match the attachment name.", "fx:DocumentFileName stimmt nicht mit dem Namen des Anhangs überein."),
    "PROFIL-001": ("Profile declared in XMP differs from the XML profile (BT-24).", "Das im XMP angegebene Profil weicht vom XML-Profil (BT-24) ab."),
    "PROFIL-002": ("Unknown profile identifier (BT-24); checked as EN 16931.", "Unbekannte Profilkennung (BT-24); geprüft als EN 16931."),
    "XML-001": ("The XML is not well-formed.", "Das XML ist nicht wohlgeformt."),
    "XML-002": ("The document is neither a CII nor a UBL invoice.", "Das Dokument ist weder eine CII- noch eine UBL-Rechnung."),
    "XML-003": ("ZUGFeRD 1.0 format is no longer supported.", "Das Format ZUGFeRD 1.0 wird nicht mehr unterstützt."),
    "XML-004": ("The XML contains a forbidden DOCTYPE/ENTITY declaration.", "Das XML enthält eine unzulässige DOCTYPE/ENTITY-Deklaration."),
    "XSD-001": ("The XML does not conform to its XML schema (XSD).", "Das XML entspricht nicht seinem XML-Schema (XSD)."),
}
GENERIQUE = {"fr": "Règle officielle non respectée : voir le texte de la règle.",
             "en": "Official rule violated: see the rule text.",
             "de": "Offizielle Regel verletzt: siehe Regeltext."}
VERDICTS = {"fr": {"valide": "valide", "invalide": "invalide", "non_verifiable": "non vérifiable"},
            "en": {"valide": "valid", "invalide": "invalid", "non_verifiable": "not verifiable"},
            "de": {"valide": "gültig", "invalide": "ungültig", "non_verifiable": "nicht prüfbar"}}


MENTIONS = {"en": "Technical check, not a certification: this tool is not an approved platform and sends nothing to the tax administration. No file is kept.",
            "de": "Technische Prüfung, keine Zertifizierung: Dieses Werkzeug ist keine zugelassene Plattform und übermittelt nichts an die Finanzverwaltung. Es wird keine Datei gespeichert."}
GRAVITES = {"en": {"erreur": "error", "avertissement": "warning", "information": "information"},
            "de": {"erreur": "Fehler", "avertissement": "Warnung", "information": "Hinweis"}}
RAPPORT = {"fr": ("Format", "Profil", "Gravité", "Code", "Message", "Emplacement"),
           "en": ("Format", "Profile", "Severity", "Code", "Message", "Location"),
           "de": ("Format", "Profil", "Schweregrad", "Code", "Meldung", "Position")}


def message(code, langue, francais, officiel=""):
    if langue == "fr":
        return francais
    if code in EN_DE:
        return EN_DE[code][0 if langue == "en" else 1]
    officiel = " ".join((officiel or "").split())
    if officiel:
        return ("Official rule violated: " if langue == "en" else "Offizielle Regel verletzt: ") + officiel
    return GENERIQUE[langue]
