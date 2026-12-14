"""Conservative multilingual financial schema recognition."""

import re
import unicodedata
from difflib import SequenceMatcher

from costleak.ingestion.csv_headers import ALIASES


MULTILINGUAL = {
    "transaction_id": (
        "transaction reference", "transaction identifier",
        "transaktionsnummer", "id de transaccion",
    ),
    "invoice_id": (
        "invoice reference", "bill id", "bill number",
        "rechnungsnummer", "numero de factura",
        "numero de facture",
    ),
    "payment_date": (
        "check date", "paid on", "date of payment",
        "zahlungsdatum", "fecha de pago",
        "date de paiement",
    ),
    "supplier_id": (
        "vendor identifier", "lieferantennummer",
        "codigo de proveedor",
    ),
    "supplier_name": (
        "vendor", "supplier", "payee",
        "lieferantenname", "nombre del proveedor",
        "nom du fournisseur",
    ),
    "product_id": (
        "sku", "article number", "artikelnummer",
        "codigo de producto",
    ),
    "product_name": (
        "item description", "product description",
        "nombre del producto", "produktname",
    ),
    "category": (
        "item category", "warengruppe",
        "categoria", "categorie",
    ),
    "quantity": (
        "units", "menge", "cantidad", "quantite",
    ),
    "unit_price": (
        "unit cost", "stuckpreis",
        "precio unitario", "prix unitaire",
    ),
    "total_amount": (
        "amount", "amount paid", "paid value",
        "net payment amount", "zahlungsbetrag",
        "importe pagado", "montant paye",
    ),
    "currency": (
        "waehrung", "wahrung", "moneda", "devise",
    ),
    "department": (
        "cost centre", "cost center",
        "kostenstelle", "centro de coste",
        "centre de cout",
    ),
    "payment_method": (
        "payment type", "zahlungsart",
        "metodo de pago", "mode de paiement",
    ),
    "payment_status": (
        "zahlungsstatus", "estado del pago",
        "statut du paiement",
    ),
}


def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value if not unicodedata.combining(c)
    )
    value = value.casefold()
    return re.sub(r"[\W_]+", " ", value).strip()


def build_index():
    index = {}

    for field, aliases in ALIASES.items():
        for alias in (field, *aliases):
            index.setdefault(normalize(alias), {})[field] = (
                1.0, "canonical_or_known_alias"
            )

    for field, aliases in MULTILINGUAL.items():
        for alias in aliases:
            index.setdefault(normalize(alias), {}).setdefault(
                field, (0.90, "semantic_alias")
            )

    return index


INDEX = build_index()


def recognize(headers):
    results = []

    for header in headers:
        key = normalize(header)
        matches = dict(INDEX.get(key, {}))

        # Never infer invoice identifiers from contract
        # or voucher references.
        blocked = bool(
            re.search(r"\b(voucher|contract)\b", key)
        )

        if not matches and not blocked and 5 <= len(key) <= 80:
            for alias, fields in INDEX.items():
                similarity = SequenceMatcher(
                    None, key, alias
                ).ratio()

                if similarity >= 0.86:
                    for field in fields:
                        score = round(similarity * 0.90, 4)
                        previous = matches.get(field, (0, ""))

                        if score > previous[0]:
                            matches[field] = (
                                score, "fuzzy_match"
                            )

        ranked = sorted(
            matches.items(),
            key=lambda item: (-item[1][0], item[0]),
        )

        candidates = [
            {
                "field": field,
                "score": score,
                "reason": reason,
            }
            for field, (score, reason) in ranked
        ]

        results.append({
            "column": header,
            "candidates": candidates,
            "ambiguous": (
                len(candidates) > 1
                and candidates[0]["score"]
                - candidates[1]["score"] <= 0.05
            ),
            "requires_confirmation": True,
        })

    return results
