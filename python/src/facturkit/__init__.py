"""facturkit — noyau de validation de factures électroniques (Factur-X, ZUGFeRD, XRechnung, EN 16931, Peppol BIS Billing 3, UBL, CII).

Double licence : AGPL-3.0-or-later (édition communautaire) ou licence commerciale (voir LICENCE-COMMERCIALE.md).
Contrôle technique, pas une certification : réussir les corpus officiels ne vaut pas agrément.
"""
import os
from pathlib import Path

__version__ = "0.1.5"
from . import ressources as _r

os.environ.setdefault("VALIDFACTURE_BRIQUES", str(_r.dossier() / "briques"))
_r.configurer_verapdf()
from .api import valider, PROFILS  # noqa: E402,F401
