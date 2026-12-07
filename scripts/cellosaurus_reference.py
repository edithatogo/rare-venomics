"""Bounded Cellosaurus reference projection; never a molecular admission."""

from __future__ import annotations

import csv
import io
import re

ACCESSION = re.compile(r"CVCL_[A-Z0-9]{4}")
TAXON = re.compile(r"NCBI_TaxID=([0-9]+)")
KO_GENE = re.compile(r"HGNC:[0-9]+;\s*([A-Z][A-Z0-9-]*)")
FIELD_ALIASES = {"knockout": "ko", "problematic": "prob"}
FIELDS = {"id", "ac", "acas", "ox", "hi", "ca", "ko", "dt", "prob", "caution"}


def parse_record(payload: str, requested: str, workbook_genes: list[str]) -> dict[str, object]:
    """Validate one projected TSV record and retain curated public labels only.

    Gene-label agreement is a source annotation comparison, not validation
    of zygosity, actual molecular knockout, culture, assay or participant.
    """
    if not ACCESSION.fullmatch(requested):
        raise ValueError("invalid requested accession")
    if len(payload.encode("utf-8")) > 128 * 1024:
        raise ValueError("reference response exceeds metadata budget")
    rows = list(csv.reader(io.StringIO(payload), delimiter="\t", strict=True))
    if len(rows) != 2:
        raise ValueError("expected one projected TSV record")
    header, values = rows
    names = [FIELD_ALIASES.get(name.lower(), name.lower()) for name in header]
    if len(names) != len(set(names)) or set(names) != FIELDS or len(values) != len(names):
        raise ValueError("unexpected projected TSV schema")
    row = dict(zip(names, values, strict=True))
    primary = row["ac"].strip()
    if not ACCESSION.fullmatch(primary):
        raise ValueError("invalid primary accession")
    aliases = sorted(set(ACCESSION.findall(row["acas"])))
    if requested != primary and requested not in aliases:
        raise ValueError("unrelated returned accession")
    name = row["id"].strip()
    category = row["ca"].strip()
    taxa = sorted(set(TAXON.findall(row["ox"])))
    parents = sorted(set(ACCESSION.findall(row["hi"])))
    if not name or not category or not taxa or len(name) > 512 or len(category) > 128:
        raise ValueError("missing or oversized reference identity")
    if row["hi"].strip() and not parents:
        raise ValueError("unparseable parent relation")
    if primary in parents:
        raise ValueError("self parent relation")
    genes = sorted(set(KO_GENE.findall(row["ko"])))
    if not workbook_genes:
        gene_relation = "workbook_gene_unreported"
    elif not genes:
        gene_relation = "registry_gene_unreported"
    elif set(workbook_genes) == set(genes):
        gene_relation = "concordant"
    else:
        gene_relation = "discordant_or_incomplete"
    if re.search(r"\bpartial\s+KO\b", name, re.IGNORECASE):
        perturbation = "partial_KO"
    elif re.search(r"\bKO\b", name):
        perturbation = "KO_name"
    elif name.endswith("-/-"):
        perturbation = "biallelic_name_signal"
    else:
        perturbation = "unreported"
    return {
        "requested_accession": requested,
        "primary_accession": primary,
        "identity_relation": "primary" if primary == requested else "secondary",
        "recommended_name": name,
        "category": category,
        "taxon_ids": taxa,
        "parent_accessions": parents,
        "entry_history": row["dt"][:512],
        "knockout_gene_labels": genes,
        "knockout_field_present": bool(row["ko"].strip()),
        "perturbation_name_signal": perturbation,
        "workbook_gene_labels": sorted(set(workbook_genes)),
        "gene_signal_relation": gene_relation,
        "problematic_annotation_present": bool(row["prob"].strip()),
        "caution_annotation_present": bool(row["caution"].strip()),
        "scientific_admission": False,
    }
