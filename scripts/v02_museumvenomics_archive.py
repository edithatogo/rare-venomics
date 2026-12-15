"""Qualify one MuseumVenomics archive offline; inspect identities, never measurements."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import platform
import re
import stat
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import cast

from v02_crotalus_source import checked_bytes, table, unlinked

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "DEsquerre-MuseumVenomics-44f7965/"
ARCHIVE_BYTES = 556010
ARCHIVE_SHA256 = "3d71fd5471ad502aa14682f8f6162aa82fc5215a4d1b90e084a5d2959bb26b15"
ARCHIVE_MD5 = "58a6689ac0e94f601fb0e406173e2452"
AUTHOR_COMMIT = "44f7965fc77f019da1f3cba59ebb2effec3739c9"
AUTHOR_TREE = "14f0f80fcf197daeefd0b44aaf047deb7e0b095b"
MAX_MEMBERS = 16
MAX_MEMBER_BYTES = 4 * 1024 * 1024
MAX_EXPANDED_BYTES = 16 * 1024 * 1024
CHUNK = 1024 * 1024
SUMMARY = "SummaryResults_ThisStudy.csv"
LITERATURE = "PublishedProteomes.csv"
MASSSPEC = "MassSpecData.csv"
CODE = "MuseumVenomics_analysis.R"
TREE = "squamates_Title_Science2024_ultrametric_constrained.tre"
CONTENT_FILES = {SUMMARY, LITERATURE, MASSSPEC, CODE, "README.md"}
Pin = tuple[int, str, str]
Record = dict[str, object]
Row = dict[str, str]
MEMBER_PINS: dict[str, Pin] = {
    ".gitattributes": (
        66,
        "1a1dbe176bc233b499d35a57db7513f2941c99ab9759f177830c9149be99005b",
        "dfe0770424b2a19faf507a501ebfc23be8f54e7b",
    ),
    "LICENSE": (
        7048,
        "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
        "0e259d42c996742e9e3cba14c677129b2c1b6311",
    ),
    MASSSPEC: (
        2831947,
        "2a4cf15f7bef407695f044a83b44cf26204001529331ab094cb1ae5f0de78b62",
        "9be69ffb79b12d43b7b4efd2c001df67274560e3",
    ),
    CODE: (
        34000,
        "a356ca93fc9d80f68a49167fac44bebb13f4f62d115f8bdc7e479a75c8e481b4",
        "085443effb59a53e5b95b0d64cb88ca6fe496632",
    ),
    LITERATURE: (
        201488,
        "67d0a1683ca0be279c3e7a075ca7a7c366995af8e8698a676e53a38b0dc1c7c8",
        "fbb65aabe37f61b98bcf1a1868edeca5abffad1c",
    ),
    "README.md": (
        7804,
        "451d91383a84d58b7a8a5d2c8bde8dabb86b828c4f76cdfea87d7de606cc0841",
        "d19c41e1fae20814634e55502158314bb238ecf8",
    ),
    SUMMARY: (
        29455,
        "e587097539842fcc03cb5eae0e7bc100b4f9485a7872065e63b9c76779e5a81a",
        "804533ade4f7a431c85653bd6b603ee3fd17c6a7",
    ),
    TREE: (
        296587,
        "269f8f0c8da3e950d6d4b8c40e4247d35b336d2c17cd21e8e596f73e93e54abe",
        "71fba147bcebcaa1791572a7f274039b7defeb0b",
    ),
}
SUMMARY_FIELDS = (
    "Sample",
    "D.E.Venom.Collection.Number",
    "Family",
    "Genus",
    "Species",
    "Species2",
    "Form_short",
)
MASS_FIELDS = (
    "Fasta headers",
    "D E Venom Collection Number",
    "Family",
    "Genus",
    "Species",
    "Form_short",
)
FIELDS = {
    SUMMARY: SUMMARY_FIELDS,
    LITERATURE: (*SUMMARY_FIELDS, "Reference", "DOI"),
    MASSSPEC: MASS_FIELDS,
}
ANNOTATIONS = ("Protein", "Family", "Group", "Subgroup", "Function", "Notes", "UniProt_ID")
COMMON_FIELDS = ("Family", "Genus", "Species", "Form_short")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def inspect_members(raw: bytes, pins: dict[str, Pin]) -> tuple[dict[str, bytes], Record]:
    """Hash bounded member streams; retain only the five explicitly consumed text files."""
    contents: dict[str, bytes] = {}
    identities: list[Record] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        expanded = sum(entry.file_size for entry in entries)
        require(0 < len(entries) <= MAX_MEMBERS, "ZIP member-count bound exceeded")
        require(len(names) == len(set(names)), "Duplicate ZIP member")
        require(expanded <= MAX_EXPANDED_BYTES, "ZIP expanded-byte bound exceeded")
        for entry in entries:
            name = entry.filename
            relative = PurePosixPath(name.rstrip("/"))
            require(
                bool(relative.parts)
                and not relative.is_absolute()
                and str(relative) == name.rstrip("/")
                and not any(part in (".", "..", ".git") for part in relative.parts)
                and "\\" not in name
                and ":" not in name
                and "\x00" not in entry.orig_filename,
                "Unsafe or noncanonical ZIP path",
            )
            mode = stat.S_IFMT(entry.external_attr >> 16)
            require(
                not entry.flag_bits & 1
                and mode in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)
                and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                "Unsupported ZIP member type, encryption or compression",
            )
            require(0 <= entry.file_size <= MAX_MEMBER_BYTES, "ZIP member-byte bound exceeded")
            require(not entry.is_dir() or entry.file_size == 0, "Nonempty ZIP directory")
        require(set(names) == {PREFIX, *(PREFIX + name for name in pins)}, "ZIP member set differs")
        for entry in entries:
            if entry.is_dir():
                continue
            name = entry.filename.removeprefix(PREFIX)
            size, sha256, blob = pins[name]
            require(entry.file_size == size, "ZIP member size differs from source pin")
            sha = hashlib.sha256()
            git = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
            blocks: list[bytes] = []
            count = 0
            with archive.open(entry) as stream:
                while block := stream.read(CHUNK):
                    count += len(block)
                    require(count <= size, "ZIP member exceeds declared size")
                    sha.update(block)
                    git.update(block)
                    if name in CONTENT_FILES:
                        blocks.append(block)
            require(count == size and sha.hexdigest() == sha256, "ZIP member SHA-256 differs")
            require(git.hexdigest() == blob, "ZIP member Git blob differs")
            if name in CONTENT_FILES:
                contents[name] = b"".join(blocks)
            identities.append(
                {
                    "path": name,
                    "bytes": count,
                    "sha256": sha.hexdigest(),
                    "git_blob": git.hexdigest(),
                }
            )
    return contents, {
        "entries": len(entries),
        "regular_files": len(identities),
        "directory_entries": 1,
        "expanded_bytes": expanded,
        "crc_all_regular_files": "passed",
        "member_set_matches_pinned_git_tree": True,
        "bounds": {
            "members": MAX_MEMBERS,
            "member_bytes": MAX_MEMBER_BYTES,
            "expanded_bytes": MAX_EXPANDED_BYTES,
        },
        "members": sorted(identities, key=lambda item: str(item["path"])),
    }


def literal_counts(values: list[str]) -> Record:
    counts = Counter(values)
    return {
        "distinct_literals": len(counts),
        "blank_rows": counts[""],
        "repeated_literal_groups": sum(count > 1 for count in counts.values()),
        "rows_beyond_first_occurrence": sum(count - 1 for count in counts.values()),
    }


def keyed(rows: list[Row], field: str) -> dict[str, Row]:
    labels = [row[field] for row in rows]
    require(
        bool(labels) and all(labels) and len(labels) == len(set(labels)),
        "Empty table, blank or duplicate sample label",
    )
    return dict(zip(labels, rows, strict=True))


def representation_counts(rows: list[Row]) -> Record:
    """Count literal keys within a specified representation, without taxonomy normalization."""

    def counts(selected: list[Row]) -> Record:
        result: Record = {
            "rows": len(selected),
            "distinct_genus_literals": len({row["Genus"] for row in selected}),
            "distinct_genus_space_species_keys": len(
                {row["Genus"] + " " + row["Species"] for row in selected}
            ),
        }
        if selected and "Species2" in selected[0]:
            result["distinct_species2_literals"] = len({row["Species2"] for row in selected})
            result["species2_vs_genus_space_species_mismatch_rows"] = sum(
                row["Species2"] != row["Genus"] + " " + row["Species"] for row in selected
            )
        return result

    groups = sorted({(row["Family"], row["Form_short"]) for row in rows})
    return {
        **counts(rows),
        "family_label_counts": dict(sorted(Counter(row["Family"] for row in rows).items())),
        "family_form_breakdown": [
            {
                "family_literal": family,
                "form_literal": form,
                **counts(
                    [row for row in rows if (row["Family"], row["Form_short"]) == (family, form)]
                ),
            }
            for family, form in groups
        ],
    }


def metadata_table(raw: bytes, name: str) -> tuple[list[Row], Record]:
    """Tokenize table structure; only allowlisted metadata cells enter the projection."""
    source = table(raw, ",")
    header, records = source[0], source[1:]
    fields = FIELDS[name]
    require(len(header) == len(set(header)), "Duplicate CSV header")
    require(all(field in header for field in fields), "Required metadata header missing")
    indices = [header.index(field) for field in fields]
    annotation_rows = 0
    if name == MASSSPEC:
        require(
            tuple(row[indices[0]] for row in records[:7]) == ANNOTATIONS,
            "MassSpec annotation rows differ",
        )
        annotation_rows = len(ANNOTATIONS)
        records = records[annotation_rows:]
    rows = [
        {field: row[index] for field, index in zip(fields, indices, strict=True)} for row in records
    ]
    keyed(rows, fields[0])
    if name != LITERATURE:
        require(
            all(row[fields[0]].startswith("iBAQ ") and len(row[fields[0]]) > 5 for row in rows),
            "Unexpected sample-row label",
        )
    result: Record = {
        "column_count": len(header),
        "data_rows_including_annotations": len(source) - 1,
        "annotation_rows": annotation_rows,
        "sample_or_profile_rows": len(rows),
        "consumed_metadata_fields": list(fields),
        "consumed_column_indices_zero_based": indices,
        "uninterpreted_columns": len(header) - len(fields),
        "encoding": "utf-8-sig",
        "delimiter": ",",
        "rectangular_csv": True,
        "sample_label_counts": literal_counts([row[fields[0]] for row in rows]),
        "collection_label_counts": literal_counts([row[fields[1]] for row in rows]),
        "form_label_counts": dict(sorted(Counter(row["Form_short"] for row in rows).items())),
        "representation_counts": representation_counts(rows),
    }
    if name == LITERATURE:
        result["reference_label_counts"] = literal_counts([row["Reference"] for row in rows])
        result["doi_label_counts"] = literal_counts([row["DOI"] for row in rows])
        result["all_collection_labels_equal_reference_literals"] = all(
            row[fields[1]] == row["Reference"] for row in rows
        )
    return rows, result


def compare_tables(summary: list[Row], mass: list[Row]) -> Record:
    left, right = keyed(summary, "Sample"), keyed(mass, "Fasta headers")
    shared = sorted(left.keys() & right.keys())
    columns = [
        ("D.E.Venom.Collection.Number", "D E Venom Collection Number"),
        *((field, field) for field in COMMON_FIELDS),
    ]
    differences = [
        {
            "sample": label,
            "summary_field": first,
            "massspec_field": second,
            "summary_literal": left[label][first],
            "massspec_literal": right[label][second],
        }
        for label in shared
        for first, second in columns
        if left[label][first] != right[label][second]
    ]
    return {
        "join": "exact full sample label; no normalization",
        "shared_labels": len(shared),
        "massspec_only_labels": len(right.keys() - left.keys()),
        "summary_only_labels": len(left.keys() - right.keys()),
        "compared_metadata_fields": [list(pair) for pair in columns],
        "shared_metadata_differences": differences,
    }


def verify_inventory(
    summary: list[Row], mass: list[Row], pairs: list[tuple[str, str, str]], omitted: list[str]
) -> Record:
    left, right = keyed(summary, "Sample"), keyed(mass, "Fasta headers")
    omitted_labels = {
        one_match(mass, identifier, "Fasta headers")["Fasta headers"] for identifier in omitted
    }
    paired_labels = {
        one_match(summary, identifier)["Sample"]
        for _, venom, gland in pairs
        for identifier in (venom, gland)
    }
    require(
        right.keys() - left.keys() == omitted_labels,
        "Complete MassSpec-only set differs from declared omissions",
    )
    require(
        left.keys() - right.keys() == paired_labels - right.keys(),
        "Complete summary-only set differs from absent declared pair members",
    )
    return {
        "complete_massspec_only_set_equals_readme_omissions": True,
        "complete_summary_only_set_equals_absent_declared_pair_members": True,
    }


def one_match(rows: list[Row], identifier: str, field: str = "Sample") -> Row:
    matches = matching(rows, identifier, field)
    require(len(matches) == 1, "Missing or ambiguous declared sample identifier")
    return matches[0]


def matching(rows: list[Row], identifier: str, field: str = "Sample") -> list[Row]:
    require(bool(identifier), "Empty declared sample identifier")
    pattern = re.compile(r"^iBAQ " + re.escape(identifier) + r"(_|$)")
    return [row for row in rows if pattern.search(row[field])]


def literal_vector(body: str) -> list[str]:
    values = re.findall(r'"([^"\\\r\n]+)"', body)
    remainder = re.sub(r'"[^"\\\r\n]+"', "", body).replace(",", "").strip()
    require(
        bool(values) and not remainder and len(values) == len(set(values)),
        "Unsupported or duplicate source literal vector",
    )
    return values


def code_vector(code: str, name: str) -> list[str]:
    matches = re.findall(rf"(?m)^\s*{re.escape(name)}\s*<-\s*c\(([^)]*)\)", code)
    require(len(matches) == 1, "Missing or repeated source vector declaration")
    return literal_vector(matches[0])


def code_pairs(code: str) -> list[tuple[str, str, str]]:
    blocks = re.findall(r"(?ms)^same_specimen_pairs\s*<-\s*data.frame\((.*?)^\)", code)
    require(len(blocks) == 1, "Missing or repeated pair declaration")
    vectors: list[list[str]] = []
    for field in ("Species", "Venom", "Gland"):
        matches = re.findall(rf"\b{field}\s*=\s*c\(([^)]*)\)", blocks[0])
        require(len(matches) == 1, "Missing or repeated pair field")
        vectors.append(literal_vector(matches[0]))
    require(len({len(vector) for vector in vectors}) == 1, "Pair vector lengths differ")
    identifiers = vectors[1] + vectors[2]
    require(
        len(identifiers) == len(set(identifiers)), "Pair declarations reuse a sample identifier"
    )
    return list(zip(vectors[0], vectors[1], vectors[2], strict=True))


def review_pairs(code: str, summary: list[Row], mass: list[Row]) -> list[Record]:
    records: list[Record] = []
    for species, venom, gland in code_pairs(code):
        first, second = one_match(summary, venom), one_match(summary, gland)
        require(
            first["Form_short"] == "MilkedVenom" and second["Form_short"] == "PreservedFixedGland",
            "Declared pair form mismatch",
        )
        require(
            all(
                row["Species2"] == species and f"{row['Genus']} {row['Species']}" == species
                for row in (first, second)
            )
            and first["Family"] == second["Family"],
            "Declared pair taxon mismatch",
        )
        records.append(
            {
                "declared_species": species,
                "venom_id": venom,
                "gland_id": gland,
                "summary_matches_per_id": 1,
                "exact_taxon_and_form_agreement": True,
                "massspec_full_label_presence": {
                    "venom": any(row["Fasta headers"] == first["Sample"] for row in mass),
                    "gland": any(row["Fasta headers"] == second["Sample"] for row in mass),
                },
                "same_individual_status": "author-declared; not independent animal proof",
            }
        )
    return records


def readme_ids(readme: str) -> tuple[list[str], list[str]]:
    sections = re.findall(
        r"Nine samples that failed quality control are not included:(.*?)\n\n### ", readme, re.S
    )
    require(len(sections) == 1, "Missing or repeated README exclusion paragraph")
    parts = sections[0].split("analysed instead (")
    require(len(parts) == 2, "README replacement declaration differs")
    ids = [re.findall(r"\bDEVC_\d+(?:_[gv])?\b", part) for part in parts]
    omitted, replacements = ids
    require(
        len(omitted) == 9 and len(replacements) == 2 and len(set(omitted + replacements)) == 11,
        "README exclusion identifiers differ",
    )
    require(
        all(value.endswith("_g") for value in omitted[-2:])
        and all(value.endswith("_v") for value in replacements),
        "README replacement suffixes differ",
    )
    return omitted, replacements


def review_exclusions(
    readme: str, code: str, summary: list[Row], mass: list[Row], literature: list[Row]
) -> Record:
    omitted, retained = readme_ids(readme)
    for identifier in omitted:
        one_match(mass, identifier, "Fasta headers")
        require(not matching(summary, identifier), "README omission remains in summary")
    replacements: list[Record] = []
    for old, new in zip(omitted[-2:], retained, strict=True):
        original = one_match(mass, old, "Fasta headers")
        replacement = one_match(summary, new)
        one_match(mass, new, "Fasta headers")
        require(
            all(original[field] == replacement[field] for field in COMMON_FIELDS),
            "Declared replacement metadata mismatch",
        )
        replacements.append(
            {
                "omitted_id": old,
                "retained_id": new,
                "retained_form_literal": replacement["Form_short"],
                "same_gland_status": "README-declared replacement",
            }
        )
    age = code_vector(code, "age_excluded_glands")
    for identifier in age:
        require(
            one_match(summary, identifier)["Form_short"] == "PreservedFixedGland",
            "Age exclusion form mismatch",
        )
    pca = code_vector(code, "excluded_published_pca")
    for label in pca:
        require(
            sum(row["Sample"] == label for row in literature) == 1,
            "Missing or ambiguous literature PCA exclusion",
        )
    return {
        "readme_omitted_ids": omitted,
        "all_omitted_ids_present_once_in_massspec": True,
        "all_omitted_ids_absent_from_summary": True,
        "suffixes_preserved": True,
        "readme_reason_groups": {
            "labelling_concern": omitted[:1],
            "low_content_and_or_divergent_profile": omitted[1:7],
            "same_gland_replacement": omitted[7:],
        },
        "reason_limit": "README statements, not independently recomputed QC failures",
        "same_gland_replacements": replacements,
        "age_analysis_only_ids": age,
        "age_excluded_ids_still_in_summary": len(age),
        "pca_only_literature_labels": pca,
        "pca_excluded_profiles_still_in_literature": len(pca),
        "exclusions_applied_to_input_tables": False,
    }


def qualify(archive_path: Path) -> Record:
    raw, _ = checked_bytes(archive_path, ARCHIVE_SHA256)
    require(len(raw) == ARCHIVE_BYTES, "Archive byte count differs")
    require(
        hashlib.md5(raw, usedforsecurity=False).hexdigest() == ARCHIVE_MD5,
        "Archive provider MD5 differs",
    )
    contents, archive = inspect_members(raw, MEMBER_PINS)
    archive.update(
        {
            "bytes": len(raw),
            "sha256": digest(raw),
            "provider_md5": ARCHIVE_MD5,
            "author_commit": AUTHOR_COMMIT,
            "author_git_tree": AUTHOR_TREE,
        }
    )
    rows: dict[str, list[Row]] = {}
    tables: dict[str, Record] = {}
    for name in FIELDS:
        rows[name], tables[name] = metadata_table(contents[name], name)
    code, readme = contents[CODE].decode("utf-8"), contents["README.md"].decode("utf-8")
    join = compare_tables(rows[SUMMARY], rows[MASSSPEC])
    join.update(
        verify_inventory(rows[SUMMARY], rows[MASSSPEC], code_pairs(code), readme_ids(readme)[0])
    )
    mass_labels = {row["Fasta headers"] for row in rows[MASSSPEC]}
    selections = {
        "full_summary": rows[SUMMARY],
        "preserved_fixed_gland_only": [
            row for row in rows[SUMMARY] if row["Form_short"] == "PreservedFixedGland"
        ],
        "both_gland_forms": [
            row
            for row in rows[SUMMARY]
            if row["Form_short"] in ("PreservedFixedGland", "FrozenEthanolGland")
        ],
        "shared_full_label_summary_all_forms": [
            row for row in rows[SUMMARY] if row["Sample"] in mass_labels
        ],
    }
    return {
        "schema_version": 1,
        "scope": "Pinned archive identity and allowlisted source metadata",
        "archive": archive,
        "tables": tables,
        "summary_massspec_join": join,
        "summary_selections": {
            name: representation_counts(selected) for name, selected in selections.items()
        },
        "declared_pairs": review_pairs(code, rows[SUMMARY], rows[MASSSPEC]),
        "exclusions": review_exclusions(
            readme, code, rows[SUMMARY], rows[MASSSPEC], rows[LITERATURE]
        ),
        "execution": {
            "python": platform.python_version(),
            "script_sha256": digest(Path(__file__).read_bytes()),
            "helper_sha256": {
                name: digest((ROOT / "scripts" / name).read_bytes())
                for name in ("v02_crotalus_source.py", "venomics_metadata.py")
            },
        },
        "physical_animal_count": None,
        "analysis_admitted": False,
        "biological_analysis_performed": False,
        "author_code_executed": False,
        "publication_performed": False,
        "limits": [
            "Counts describe source representations and literal labels, not independent animals.",
            "Quantitative cells are tokenized for CSV shape only; no values are interpreted.",
            "Phylogeny, licence and attribute members are hashed only.",
            "Pair and exclusion declarations are read as text; author analyses are not replayed.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = cast(Path, args.output)
        unlinked(output)
        result = qualify(cast(Path, args.archive))
        with output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    except (OSError, ValueError, csv.Error, zipfile.BadZipFile, RuntimeError):
        print("Archive qualification failed; no completed receipt is asserted", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
