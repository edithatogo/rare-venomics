#!/usr/bin/env python3
"""Publish only a reviewed, content-hashed manifest through the official Hub API."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import IncompleteRead
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Literal, NotRequired, Protocol, TypedDict, cast
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if TYPE_CHECKING:
    from huggingface_hub import HfApi


class ObjectFields(TypedDict):
    path_in_repo: str
    size_bytes: int
    sha256: str
    redistribution_basis: str
    local_path: NotRequired[str]
    git_blob: NotRequired[str]
    md5: NotRequired[str]
    replace_if_sha256: NotRequired[str]
    replace_if_size_bytes: NotRequired[int]


class MetadataObject(ObjectFields):
    kind: Literal["metadata"]
    source_path: str


class RetainedObject(ObjectFields):
    kind: Literal["retained_artifact"]
    source_path: str


class ArchiveObject(ObjectFields):
    kind: Literal["source_archive"]
    cache_path: str
    source_url: str
    accession: str


class ExternalObject(ObjectFields):
    kind: Literal["external_source"]
    cache_path: str
    source_url: str


class Manifest(TypedDict):
    schema_version: int
    repo_id: str
    source_repository: NotRequired[str]
    release_id: str
    objects: list[MetadataObject | RetainedObject | ArchiveObject | ExternalObject]


class Arguments(argparse.Namespace):
    manifest: Path
    root: Path
    data_root: Path
    source_revision: str | None
    receipt: Path
    upload: bool
    fetch_sources: bool
    no_overwrite: bool


REPOSITORY = "https://github.com/edithatogo/rare-omics-atlas"
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
CHUNK = 8 * 1024 * 1024
SMALL_FILE = 10 * 1024 * 1024
ZENODO_SOURCES = (
    "https://zenodo.org/records/13905094/files/Table%20S2_nMOST-LSD_proteome-lipidome.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S1%20-%20KO_MiSeq.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S3_CrossOme_Cluster_Signatures.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S4_nMOST-4KO.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S5_TMTproteomics_Ctrl-NPC2_GluGalFAC.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S6%20-%20iN_neurogenesis_nDIA_LFQ.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S1.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S2.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S3.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S4.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S5.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Dataset%20S6.xlsx?download=1",
    "https://zenodo.org/records/17296003/files/Key%20Resource%20Table.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S5_nMOST-LSD_proteome-lipidome.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Table%20S7_Source%20Data%20File.xlsx?download=1",
    "https://zenodo.org/records/13905094/files/Key%20Resource%20Table.xlsx?download=1",
    "https://zenodo.org/records/19193703/files/Key%20Resource%20Table_20260409.xlsx?download=1",
    "https://zenodo.org/records/19193703/files/SourceDataFile_20260503.xlsx?download=1",
    "https://zenodo.org/api/records/13926742/files/systact-code.zip/content",
)
CPIC_PREFIX = (
    "https://raw.githubusercontent.com/cpicpgx/cpic-data/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/"
)
CPIC_TABLE_PREFIX = "https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/"
CPIC_WORKBOOK_SOURCES = (
    CPIC_TABLE_PREFIX + "CACNA1S_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "CYP2B6_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "CYP2C19_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "CYP2C9_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "CYP2D6_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "CYP3A5_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "DPYD_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "NUDT15_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "RYR1_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "SLCO1B1_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "TPMT_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "UGT1A1_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "ABCG2_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "G6PD_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "NAT2_Diplotype_Phenotype_Table.xlsx",
    CPIC_TABLE_PREFIX + "MT-RNR1_Diplotype_Phenotype_Table.xlsx",
)
# Exact same reviewed workbook names at the separately pinned edition.
CPIC_WORKBOOK_SOURCES_20261211 = tuple(
    url.replace("2026-10-26", "2026-12-11") for url in CPIC_WORKBOOK_SOURCES
)
REVIEWED_DATA_SOURCES: tuple[str, ...] = (
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC10851270.1/Table1.XLSX",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC10851270.1/Table2.XLSX",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC10851270.1/Table3.XLSX",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/Original-data%20for%20metabolite%20identification.xlsx",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/Original-data%20of%20plasma%20metabolite%20content.xlsx",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/a_MTBLS9306_LC-MS_negative_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/a_MTBLS9306_LC-MS_positive_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/m_MTBLS9306_LC-MS_negative_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/m_MTBLS9306_LC-MS_positive_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/s_MTBLS9306.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/Lipid_negative_mode_data.csv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/Lipid_positive_mode_data.csv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/Neg_Mode_Metabolite_data.csv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/Pos_Mode_Metabolite_data.csv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/a_MTBLS5430_LC-MS_lipidomics_negative_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/a_MTBLS5430_LC-MS_lipidomics_positive_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/a_MTBLS5430_LC-MS_metabolomics_negative_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/a_MTBLS5430_LC-MS_metabolomics_positive_reverse-phase_metabolite_profiling.txt",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/m_MTBLS5430_LC-MS_lipidomics_negative_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/m_MTBLS5430_LC-MS_lipidomics_positive_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/m_MTBLS5430_LC-MS_metabolomics_negative_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/m_MTBLS5430_LC-MS_metabolomics_positive_reverse-phase_metabolite_profiling_v2_maf.tsv",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/s_MTBLS5430.txt",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC8473211.1/toxins-13-00654-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC9503785.1/toxins-14-00613-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC9610966.1/toxins-14-00657-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC6563188.1/toxins-11-00246-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC8618272.1/toxins-13-00800-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11599746.1/41467_2024_54684_MOESM1_ESM.pdf",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11599746.1/41467_2024_54684_MOESM2_ESM.pdf",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11599746.1/41467_2024_54684_MOESM4_ESM.xlsx",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE126nnn/GSE126575/suppl/GSE126575_venomseq_25venoms-vs-imr32_counts.csv.gz",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575&targ=gsm&form=text&view=brief",
    "https://www.mdpi.com/article/10.3390/toxins16060276/s1",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11209077.1/toxins-16-00276-s001.zip",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11020875.1/pntd.0012072.s001.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC11020875.1/pntd.0012072.s002.xlsx",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2B.tsv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D+KMT2B_withoutKMT2D5.tsv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D.tsv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D_withoutKMT2D5.tsv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_AllSampleDetection.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_AllSampleSignal.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_Non-Normalized_AllSampleBeta.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_Normalized_AllSampleBetaPrime.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE62nnn/GSE62219/suppl/GSE62219_processed_DIPP.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE62nnn/GSE62219/suppl/GSE62219_signal_intenstities_DIPP.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE83nnn/GSE83334/suppl/GSE83334_non_normalized.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE132nnn/GSE132181/suppl/GSE132181_BetaValues.csv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE132nnn/GSE132181/suppl/GSE132181_MethUnmeth.csv.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE191nnn/GSE191274/suppl/GSE191274_Raw_counts.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE152nnn/GSE152421/suppl/GSE152421_raw_counts.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE152nnn/GSE152421/suppl/GSE152421_processed_data.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE261nnn/GSE261305/suppl/GSE261305_RCC_files_Final.xlsx",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE261nnn/GSE261305/suppl/GSE261305_normalized.xls.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE289nnn/GSE289159/suppl/GSE289159_GeneCounts_allSamples.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE309nnn/GSE309381/suppl/GSE309381_normalized_count.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE152nnn/GSE152427/suppl/GSE152427_Matrix_Signal_Intensities.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE299nnn/GSE299394/suppl/GSE299394_Sample_bVals_detP.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE116nnn/GSE116300/suppl/GSE116300_18.05.30.for.GEO.processed.M.values.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE116nnn/GSE116300/suppl/GSE116300_18.05.30.for.GEO.processed.beta.values.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE125nnn/GSE125367/suppl/GSE125367_Matrix_signal_intensities.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE167nnn/GSE167230/suppl/GSE167230_Matrix_Beta_normalized.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE128nnn/GSE128801/suppl/GSE128801_average_beta_matrix.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE128nnn/GSE128801/suppl/GSE128801_signal_intensities_matrix.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE221nnn/GSE221644/suppl/GSE221644_matrix_processed.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE191nnn/GSE191276/suppl/GSE191276_Matrix_signal_intensities.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE218nnn/GSE218186/suppl/GSE218186_Kabuki_GEO_beta_detPv2.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE86nnn/GSE86829/suppl/GSE86829_hm450_processed.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE221nnn/GSE221644/suppl/GSE221644_matrix_signal_intensities.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE269nnn/GSE269416/suppl/GSE269416_290n.DEE.metharray.normalized.beta.geo.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE86nnn/GSE86831/suppl/GSE86831_epic_processed.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE86nnn/GSE86832/suppl/GSE86832_bigTable.tsv.gz",
    "https://zenodo.org/api/records/24753265/files/snakebite_dataset_workbook.xlsx/content",
    "https://zenodo.org/api/records/24753265/files/Data_Revision_Log.txt/content",
    "https://zenodo.org/api/records/24753265/files/descriptive_statistics.csv/content",
    "https://zenodo.org/api/records/24753265/files/README.txt/content",
    "https://zenodo.org/api/records/24753265/files/test_catalog.csv/content",
    "https://zenodo.org/api/records/24753265/files/case_authentication_syndrome.csv/content",
    "https://zenodo.org/api/records/24753265/files/combined.csv/content",
    "https://zenodo.org/api/records/24753265/files/treatments.csv/content",
    "https://zenodo.org/api/records/24753265/files/Release_Announcement.txt/content",
    "https://zenodo.org/api/records/24753265/files/run_validation.R/content",
    "https://zenodo.org/api/records/24753265/files/labs.csv/content",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC12704875.1/PMC12704875.1.xml",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC12704875.1/PMC12704875.1.json",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/003/991/215/GCA_003991215.1_MVIv1/md5checksums.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/003/991/215/GCA_003991215.1_MVIv1/GCA_003991215.1_MVIv1_assembly_stats.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/003/991/215/GCA_003991215.1_MVIv1/GCA_003991215.1_MVIv1_assembly_report.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/003/991/215/GCA_003991215.1_MVIv1/GCA_003991215.1_MVIv1_genomic.fna.gz",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/003/991/215/GCA_003991215.1_MVIv1/GCA_003991215.1_MVIv1_fcs_report.txt",
    "https://sra-download.ncbi.nlm.nih.gov/traces/wgs03/wgs_aux/GE/UJ/GEUJ01/GEUJ01.1.fsa_nt.gz",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM1_ESM.xls",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM6_ESM.xlsx",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM5_ESM.matrix",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM2_ESM.xls",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM4_ESM.xls",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM8_ESM.xlsx",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM9_ESM.xlsx",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM7_ESM.xlsx",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM10_ESM.xlsx",
    "https://static-content.springer.com/esm/art%3A10.1186%2Fs12864-016-2944-3/MediaObjects/12864_2016_2944_MOESM3_ESM.xls",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC7302866.1/pntd.0008299.s001.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC7302866.1/PMC7302866.1.json",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC7302866.1/PMC7302866.1.xml",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC7302866.1/pntd.0008299.s002.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/PMC3517583.1.json",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s003.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/PMC3517583.1.xml",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s002.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s004.xlsx",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s001.xls",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s005.fasta",
    "https://pmc-oa-opendata.s3.amazonaws.com/PMC3517583.1/pone.0047866.s006.pdf",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/008/930/755/GCA_008930755.2_ASM893075v2/GCA_008930755.2_ASM893075v2_assembly_stats.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/008/930/755/GCA_008930755.2_ASM893075v2/GCA_008930755.2_ASM893075v2_fcs_report.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/008/930/755/GCA_008930755.2_ASM893075v2/GCA_008930755.2_ASM893075v2_assembly_report.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/008/930/755/GCA_008930755.2_ASM893075v2/md5checksums.txt",
    "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCA/008/930/755/GCA_008930755.2_ASM893075v2/GCA_008930755.2_ASM893075v2_genomic.fna.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE248nnn/GSE248215/suppl/GSE248215_normalized_data.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE248nnn/GSE248215/suppl/GSE248215_raw_counts.txt.gz",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE248215&targ=self&form=text&view=full",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE248215&targ=gsm&form=text&view=full",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE334nnn/GSE334138/suppl/GSE334138_gene_counts.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE334nnn/GSE334138/suppl/GSE334138_gene_tpm.txt.gz",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE334138&targ=self&form=text&view=full",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE334138&targ=gsm&form=text&view=full",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE287nnn/GSE287744/suppl/GSE287744_NSC-MRV-mRNA_rawcounts.txt.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE92nnn/GSE92866/matrix/GSE92866_series_matrix.txt.gz",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE287744&targ=self&form=text&view=full",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE287744&targ=gsm&form=text&view=brief",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866&targ=self&form=text&view=full",
    "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866&targ=gsm&form=text&view=brief",
    # Exact originals qualified in the11December2026 venomics curation package.
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438962/suppl/GSM2438962_RS-361_0001.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438963/suppl/GSM2438963_RS-361_0002.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438964/suppl/GSM2438964_RS-361_0003.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438965/suppl/GSM2438965_RS-361_0004.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438966/suppl/GSM2438966_RS-361_0005.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438967/suppl/GSM2438967_RS-361_0006.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438968/suppl/GSM2438968_RS-361_0007.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438969/suppl/GSM2438969_RS-361_0008.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438970/suppl/GSM2438970_RS-361_0010.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438971/suppl/GSM2438971_RS-361_0011.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438972/suppl/GSM2438972_RS-361_0012.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438973/suppl/GSM2438973_RS-361_0013.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438974/suppl/GSM2438974_RS-361_0014.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438975/suppl/GSM2438975_RS-361_0015.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438976/suppl/GSM2438976_RS-361_0016.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438977/suppl/GSM2438977_RS-361_0017.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438978/suppl/GSM2438978_RS-361_0018.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438979/suppl/GSM2438979_RS-361_0019.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438980/suppl/GSM2438980_RS-361_0020.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438981/suppl/GSM2438981_RS-361_0021.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438982/suppl/GSM2438982_RS-361_0022.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438983/suppl/GSM2438983_RS-361_0023.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438984/suppl/GSM2438984_RS-361_0024.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438985/suppl/GSM2438985_RS-361_0025.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438986/suppl/GSM2438986_RS-361_0026.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438987/suppl/GSM2438987_RS-361_0027.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438988/suppl/GSM2438988_RS-361_0028.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438989/suppl/GSM2438989_RS-361_0029.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438990/suppl/GSM2438990_RS-361_0030.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438991/suppl/GSM2438991_RS-361_0031.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438992/suppl/GSM2438992_RS-361_0032.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438993/suppl/GSM2438993_RS-361_0033.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438994/suppl/GSM2438994_RS-361_0034.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438995/suppl/GSM2438995_RS-361_0035.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438996/suppl/GSM2438996_RS-361_0036.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438997/suppl/GSM2438997_RS-393_0001.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438998/suppl/GSM2438998_RS-393_0002.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438999/suppl/GSM2438999_RS-393_0003.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439000/suppl/GSM2439000_RS-393_0004.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439001/suppl/GSM2439001_RS-393_0005.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439002/suppl/GSM2439002_RS-393_0006.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439003/suppl/GSM2439003_RS-393_0007.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439004/suppl/GSM2439004_RS-393_0008.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439005/suppl/GSM2439005_RS-393_0009.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439006/suppl/GSM2439006_RS-393_0010.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439007/suppl/GSM2439007_RS-393_0011.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439008/suppl/GSM2439008_RS-393_0012.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439009/suppl/GSM2439009_RS-393_0016.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439010/suppl/GSM2439010_RS-393_0017.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439011/suppl/GSM2439011_RS-393_0018.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439012/suppl/GSM2439012_RS-393_0019.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439013/suppl/GSM2439013_RS-393_0022.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439014/suppl/GSM2439014_RS-393_0023.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439015/suppl/GSM2439015_RS-393_0024.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439016/suppl/GSM2439016_RS-393_0028.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439017/suppl/GSM2439017_RS-393_0029.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439018/suppl/GSM2439018_RS-393_0030.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439019/suppl/GSM2439019_RS-393_0032.CEL.gz",
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2439nnn/GSM2439020/suppl/GSM2439020_RS-393_0033.CEL.gz",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep03_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep03_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep03_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep04_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep04_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep04_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep03_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep03_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep03_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep04_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep04_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F30_5xdil_Rep04_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep03_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep03_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep03_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep04_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep04_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F31_5xdil_Rep04_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep03_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep03_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep03_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep04_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep04_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O15_5xdil_Rep04_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep03_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep03_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep03_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep04_Run_01.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep04_Run_02.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_O16_5xdil_Rep04_Run_03.yada.ctxt",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/checksum.txt",
    "https://mdpi-res.com/d_attachment/biomolecules/biomolecules-14-00278/article_deploy/biomolecules-14-00278-s001.zip",
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE240nnn/GSE240503/suppl/GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx",
    "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC11599746/fullTextXML",
    # Exact PXD016503 deposit originals and its separate provider file manifest.
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_BA-Whole-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_PC1-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_BA4-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024978.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_PC3-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_BA2-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024983.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/ORB190913_PC-Whole-01.raw",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024985.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024979.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024977.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/F024984.dat",
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/README.txt",
    # Exact reviewed MTBLS9306 revision-2 RAW preservation tranche.
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Con-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPA-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPH-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-HAPP-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/NEG/negative-Mod-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-5.raw",
    # Exact remaining 25 MTBLS9306 RAW paths; preserve the first 35-file decision.
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Con-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPA-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPH-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-HAPP-6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS9306/FILES/RAW_FILES/POS/positive-Mod-6.raw",
    # Exact MTBLS5430 RAW originals in the source-reviewed original inventory groups.
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_24h_4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_24h_5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_BA_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_DR_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_QC6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_blank1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_blank2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/NEG/x02102022x_JF_Lip_NEG_blank3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_24h_4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_24h_5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_BA_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_DR_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_QC6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_blank1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_blank2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/LIPIDOMICS/POS/x02102022x_JF_Lip_POS_blank3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_24h_4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_24h_5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_BA_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_DR_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_QC6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_blank1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_blank2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/NEG/x02012022x_JF_NEG_blank3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_24h_4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_24h_5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_BA_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_Cont1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_Cont2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_Cont3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_1h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_1h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_1h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_24h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_24h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_24h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_3h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_3h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_3h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_6h_1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_6h_2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_DR_6h_3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC3.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC4.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC5.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_QC6.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_blank1.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_blank2.raw",
    "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/MTBLS5430/FILES/RAW_FILES/METABOLOMICS/POS/x02012022x_JF_POS_blank3.raw",
)


class ReleaseError(ValueError):
    """A known validation failure whose message contains no credentials/data values."""


@dataclass(frozen=True)
class Payload:
    path_in_repo: str
    content: Path | bytes
    size_bytes: int
    sha256: str
    git_blob_sha1: str | None


def relative_path(value: object) -> PurePosixPath:
    if not isinstance(value, str) or not value or not re.fullmatch(r"[A-Za-z0-9._/-]+", value):
        raise ReleaseError("invalid relative path")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or str(path) != value
        or any(p in (".", "..", ".git") for p in path.parts)
    ):
        raise ReleaseError("unsafe or noncanonical relative path")
    return path


def local_path(root: Path, value: object) -> Path:
    relative = relative_path(value)
    root = root.absolute()
    # Check the lexical chain before resolve() could hide a symlink.
    for ancestor in [root, *root.parents]:
        if ancestor.is_symlink():
            raise ReleaseError("symlink in local root")
    candidate = root
    for component in relative.parts:
        candidate /= component
        if candidate.is_symlink():
            raise ReleaseError("symlink in selected source path")
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise ReleaseError("source escapes its declared root")
    return candidate


def validate_source_url(url: object, accession: object) -> None:
    if not isinstance(accession, str) or not re.fullmatch(r"GSE[0-9]+", accession):
        raise ReleaseError("raw archive lacks a valid GEO accession")
    if not isinstance(url, str):
        raise ReleaseError("raw archive URL missing")
    bucket = accession[:-3] + "nnn" if len(accession[3:]) > 3 else "GSEnnn"
    expected_path = f"/geo/series/{bucket}/{accession}/suppl/{accession}_RAW.tar"
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "ftp.ncbi.nlm.nih.gov"
        or parsed.path != expected_path
        or parsed.query
        or parsed.fragment
    ):
        raise ReleaseError(
            "unsupported source URL; only exact public GEO raw archive HTTPS URLs are accepted"
        )


def generated_paths(manifest: Manifest) -> tuple[str, str]:
    prefix = f"releases/{manifest['release_id']}"
    return f"{prefix}/manifest.json", f"{prefix}/provenance.json"


def validate_external_source(url: object) -> None:
    if (
        url not in (CPIC_PREFIX + "data.tsv", CPIC_PREFIX + "LICENSE.md")
        and url not in ZENODO_SOURCES
        and url not in CPIC_WORKBOOK_SOURCES
        and url not in CPIC_WORKBOOK_SOURCES_20261211
        and url not in REVIEWED_DATA_SOURCES
    ):
        raise ReleaseError(
            "unsupported external source; only exact reviewed source URLs are accepted"
        )


def validate_manifest(value: object) -> None:
    if not isinstance(value, dict):
        raise ReleaseError("unsupported manifest schema")
    manifest = cast(dict[object, object], value)
    version = manifest.get("schema_version")
    if type(version) is not int or version != 1:
        raise ReleaseError("unsupported manifest schema")
    if manifest.get("repo_id") != HUB_REPOSITORY:
        raise ReleaseError("manifest targets a different Hub repository")
    if manifest.get("source_repository", REPOSITORY) != REPOSITORY:
        raise ReleaseError("manifest names a different GitHub source repository")
    release_id = manifest.get("release_id")
    if not isinstance(release_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", release_id
    ):
        raise ReleaseError("invalid release identifier")
    objects = manifest.get("objects")
    if not isinstance(objects, list) or not objects:
        raise ReleaseError("manifest objects must be a nonempty list")
    seen = {f"releases/{release_id}/manifest.json", f"releases/{release_id}/provenance.json"}
    for item in cast(list[object], objects):
        if not isinstance(item, dict):
            raise ReleaseError("manifest object must be a record")
        obj = cast(dict[object, object], item)
        destination = str(relative_path(obj.get("path_in_repo")))
        if destination in seen:
            raise ReleaseError("duplicate or reserved destination")
        seen.add(destination)
        size = obj.get("size_bytes")
        if type(size) is not int or size < 0:
            raise ReleaseError("invalid expected object size")
        digest = obj.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ReleaseError("invalid expected SHA-256")
        basis = obj.get("redistribution_basis")
        if not isinstance(basis, str) or not basis.strip():
            raise ReleaseError("object redistribution basis missing")
        if "local_path" in obj:
            relative_path(obj["local_path"])
        if "git_blob" in obj and (
            not isinstance(obj["git_blob"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", obj["git_blob"])
        ):
            raise ReleaseError("invalid source Git blob")
        if "md5" in obj and (
            not isinstance(obj["md5"], str) or not re.fullmatch(r"[0-9a-f]{32}", obj["md5"])
        ):
            raise ReleaseError("invalid source MD5")
        if "replace_if_sha256" in obj or "replace_if_size_bytes" in obj:
            if (
                obj.get("kind") != "metadata"
                or destination not in ("README.md", "LICENSES.md", "bronze/README.md")
                or not isinstance(obj.get("replace_if_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", str(obj.get("replace_if_sha256")))
                or type(obj.get("replace_if_size_bytes")) is not int
                or not 0 <= cast(int, obj["replace_if_size_bytes"]) <= SMALL_FILE
            ):
                raise ReleaseError("invalid bounded notice replacement")
        if obj.get("kind") in ("metadata", "retained_artifact"):
            relative_path(obj.get("source_path"))
            if "source_url" in obj or "cache_path" in obj:
                raise ReleaseError("metadata object has raw-source fields")
        elif obj.get("kind") == "source_archive":
            relative_path(obj.get("cache_path"))
            validate_source_url(obj.get("source_url"), obj.get("accession"))
            if "source_path" in obj:
                raise ReleaseError("source archive has a metadata source path")
        elif obj.get("kind") == "external_source":
            relative_path(obj.get("cache_path"))
            validate_external_source(obj.get("source_url"))
            if (
                "source_path" in obj
                or "accession" in obj
                or (obj["source_url"] in ZENODO_SOURCES and "md5" not in obj)
                or (
                    obj["source_url"] in (CPIC_PREFIX + "data.tsv", CPIC_PREFIX + "LICENSE.md")
                    and "git_blob" not in obj
                )
            ):
                raise ReleaseError(
                    "external source requires its pinned provider checksum and cache path"
                )
        else:
            raise ReleaseError("unsupported object kind")


def read_manifest(content: bytes) -> Manifest:
    def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ReleaseError("manifest contains a duplicate object key")
            result[key] = value
        return result

    value: object = json.loads(content, object_pairs_hook=unique_object)
    validate_manifest(value)
    # The validator above checks every field consumed by the publication path.
    return cast(Manifest, value)


def verify_file(path: Path, obj: ObjectFields) -> Payload:
    if path.is_symlink() or not path.is_file():
        raise ReleaseError("selected source is missing or is not a regular file")
    size = path.stat().st_size
    if size != obj["size_bytes"]:
        raise ReleaseError(f"size mismatch for {obj['path_in_repo']}")
    digest = hashlib.sha256()
    source_md5 = hashlib.md5(usedforsecurity=False) if "md5" in obj else None
    git_digest = (
        hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
        if size <= SMALL_FILE
        else None
    )
    observed_size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            observed_size += len(block)
            digest.update(block)
            if source_md5 is not None:
                source_md5.update(block)
            if git_digest is not None:
                git_digest.update(block)
    if observed_size != size or digest.hexdigest() != obj["sha256"]:
        raise ReleaseError(f"hash/size mismatch for {obj['path_in_repo']}")
    if "git_blob" in obj and (git_digest is None or git_digest.hexdigest() != obj["git_blob"]):
        raise ReleaseError("source Git blob mismatch")
    if source_md5 is not None and source_md5.hexdigest() != obj.get("md5"):
        raise ReleaseError("source MD5 mismatch")
    return Payload(
        obj["path_in_repo"],
        path,
        size,
        digest.hexdigest(),
        git_digest.hexdigest() if git_digest else None,
    )


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        # Exact source URLs are part of the reviewed allowlist. Do not follow a redirect.
        return None


def fetch_archive(path: Path, obj: ArchiveObject | ExternalObject) -> bool:
    """Return whether this invocation exclusively created the final source file."""
    if obj["kind"] == "source_archive":
        validate_source_url(obj["source_url"], obj["accession"])
    else:
        validate_external_source(obj["source_url"])
    if path.exists() or path.is_symlink():
        # Even with --fetch-sources, an existing mismatch is never silently replaced.
        verify_file(path, obj)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    if part.exists() or part.is_symlink():
        raise ReleaseError("an existing partial download requires inspection")
    created = False
    try:
        request = Request(obj["source_url"], headers={"User-Agent": "rare-omics-atlas/0.1"})
        with build_opener(NoRedirect()).open(request, timeout=90) as response:
            if response.status != 200:
                raise ReleaseError("source download did not return HTTP 200")
            with part.open("xb") as stream:
                created = True
                received = 0
                for block in iter(lambda: response.read(CHUNK), b""):
                    received += len(block)
                    if received > obj["size_bytes"]:
                        raise ReleaseError("source download exceeded expected bytes")
                    stream.write(block)
            if (
                received < obj["size_bytes"]
                and getattr(response, "headers", {}).get("Content-Length") == str(obj["size_bytes"])
            ):
                # Keep original bytes out of the transport exception and its receipts.
                raise IncompleteRead(b"", obj["size_bytes"] - received)
        verify_file(part, obj)
        if path.exists() or path.is_symlink():
            raise ReleaseError("source destination appeared during download")
        # Publish exclusively even if the destination appears after the check.
        # A rename could replace that object; no overwrite fallback is allowed.
        try:
            path.hardlink_to(part)
        except FileExistsError as exc:
            raise ReleaseError("source destination appeared during download") from exc
    finally:
        # Only remove the partial created by this invocation, never a pre-existing object.
        if created and part.exists():
            part.unlink()
    return True


def bytes_payload(path: str, content: bytes) -> Payload:
    return Payload(
        path,
        content,
        len(content),
        hashlib.sha256(content).hexdigest(),
        hashlib.sha1(
            f"blob {len(content)}\0".encode() + content, usedforsecurity=False
        ).hexdigest(),
    )


def prepare(
    manifest: Manifest,
    manifest_bytes: bytes,
    root: Path,
    data_root: Path,
    fetch_sources: bool,
    source_revision: str | None,
) -> list[Payload]:
    validate_manifest(manifest)
    if source_revision is not None and not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise ReleaseError("source revision must be a full lowercase Git SHA")
    payloads: list[Payload] = []
    for obj in manifest["objects"]:
        if obj["kind"] == "source_archive" or obj["kind"] == "external_source":
            path = local_path(data_root, obj["cache_path"])
            if fetch_sources:
                fetch_archive(path, obj)
        else:
            path = local_path(root, obj["source_path"])
        payloads.append(verify_file(path, obj))
    return release_payloads(manifest, manifest_bytes, payloads, source_revision)


def release_payloads(
    manifest: Manifest,
    manifest_bytes: bytes,
    payloads: list[Payload],
    source_revision: str | None,
) -> list[Payload]:
    payloads = list(payloads)
    manifest_path, provenance_path = generated_paths(manifest)
    payloads.append(bytes_payload(manifest_path, manifest_bytes))
    provenance = {
        "schema_version": 1,
        "source_repository": REPOSITORY,
        "source_revision": source_revision,
        "source_commit_url": f"{REPOSITORY}/commit/{source_revision}" if source_revision else None,
        "release_id": manifest["release_id"],
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "publisher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "objects": [
            {"path_in_repo": p.path_in_repo, "size_bytes": p.size_bytes, "sha256": p.sha256}
            for p in payloads
        ],
        "note": "Original source archives remain byte-identical; this provenance records publication, not scientific admission. Its own hash is recorded by the external publication receipt.",
    }
    payloads.append(
        bytes_payload(
            provenance_path, (json.dumps(provenance, indent=2, sort_keys=True) + "\n").encode()
        )
    )
    return payloads


def assert_source_checkout(
    root: Path, manifest_path: Path, manifest: Manifest, source_revision: str | None
) -> None:
    if not source_revision or not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise ReleaseError("--upload requires a full --source-revision")
    root = root.resolve()
    publisher_dir = Path(__file__).resolve().parent
    if not publisher_dir.is_relative_to(root) or not manifest_path.resolve().is_relative_to(root):
        raise ReleaseError("publisher and manifest must belong to the source checkout")
    paths = [manifest_path.resolve().relative_to(root).as_posix()]
    paths += [
        obj["source_path"]
        for obj in manifest["objects"]
        if (obj["kind"] == "metadata" or obj["kind"] == "retained_artifact")
    ]
    paths += [
        (publisher_dir / name).relative_to(root).as_posix()
        for name in ("publisher.py", "pyproject.toml", "uv.lock")
    ]

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            raise ReleaseError("source checkout validation failed")
        return result.stdout.strip()

    if git("rev-parse", "HEAD") != source_revision:
        raise ReleaseError("checkout HEAD differs from --source-revision")
    git("ls-files", "--error-unmatch", "--", *paths)
    if git("status", "--porcelain", "--", *paths):
        raise ReleaseError("selected publication inputs or publisher are not clean")


class PublicHubDownload(Protocol):
    def hf_hub_download(
        self,
        repo_id: str,
        filename: str,
        *,
        repo_type: Literal["dataset"],
        revision: str,
        token: Literal[False],
    ) -> str: ...


def public_download(repo_id: str, path: str, revision: str) -> Path:
    import huggingface_hub

    # The pinned SDK exposes overloads with unrelated untyped progress options.
    client = cast(PublicHubDownload, huggingface_hub)
    return Path(
        client.hf_hub_download(repo_id, path, repo_type="dataset", revision=revision, token=False)
    )


def verify_remote(
    api: HfApi, repo_id: str, revision: str, payloads: list[Payload]
) -> list[dict[str, object]]:
    from huggingface_hub.hf_api import RepoFile

    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ReleaseError("Hub read-back requires a full immutable revision")
    infos = api.get_paths_info(
        repo_id=repo_id,
        paths=[p.path_in_repo for p in payloads],
        revision=revision,
        repo_type="dataset",
    )
    by_path = {info.path: info for info in infos if isinstance(info, RepoFile)}
    if len(by_path) != len(payloads) or len(infos) != len(payloads):
        raise ReleaseError("Hub read-back is missing or duplicates a selected file")
    results: list[dict[str, object]] = []
    for payload in payloads:
        info = by_path.get(payload.path_in_repo)
        if info is None or info.size != payload.size_bytes:
            raise ReleaseError("Hub read-back size mismatch")
        if info.lfs is not None:
            if info.lfs.size != payload.size_bytes or info.lfs.sha256 != payload.sha256:
                raise ReleaseError("Hub LFS SHA-256 mismatch")
            method, observed = "lfs_sha256", info.lfs.sha256
        elif 0 <= payload.size_bytes <= SMALL_FILE:
            if payload.git_blob_sha1 is not None and info.blob_id != payload.git_blob_sha1:
                raise ReleaseError("Hub Git blob hash mismatch")
            # Git object identity supplements the expected SHA-256; every small
            # ordinary blob needs a bounded read from this immutable revision.
            cached = public_download(repo_id, payload.path_in_repo, revision)
            if cached.stat().st_size != payload.size_bytes:
                raise ReleaseError("Hub public read-back size mismatch")
            with cached.open("rb") as stream:
                data = stream.read(payload.size_bytes + 1)
            observed_payload = bytes_payload(payload.path_in_repo, data)
            if (
                observed_payload.size_bytes != payload.size_bytes
                or observed_payload.sha256 != payload.sha256
                or observed_payload.git_blob_sha1 != info.blob_id
            ):
                raise ReleaseError("Hub public read-back hash mismatch")
            method, observed = "download_sha256", observed_payload.sha256
        else:
            raise ReleaseError("large Hub object lacks verifiable LFS SHA-256 metadata")
        results.append(
            {
                "path_in_repo": payload.path_in_repo,
                "size_bytes": info.size,
                "local_sha256": payload.sha256,
                "verification_method": method,
                "observed_hash": observed,
                "status": "verified",
            }
        )
    return results


def publish(
    api: HfApi,
    manifest: Manifest,
    payloads: list[Payload],
    receipt: dict[str, object],
    *,
    no_overwrite: bool = False,
) -> None:
    from huggingface_hub.errors import RepositoryNotFoundError

    if any(
        "replace_if_sha256" in obj or "replace_if_size_bytes" in obj for obj in manifest["objects"]
    ):
        raise ReleaseError("use the pipeline guarded notice route for declared replacements")
    repo_id = manifest["repo_id"]
    try:
        info = api.repo_info(repo_id, repo_type="dataset")
    except RepositoryNotFoundError as exc:
        if no_overwrite or exc.response.status_code != 404:
            raise
        api.create_repo(repo_id, repo_type="dataset", private=False, exist_ok=False)
        info = api.repo_info(repo_id, repo_type="dataset")
    if info.private is not False:
        raise ReleaseError("existing Hub target is private; visibility will not be changed")
    if not isinstance(info.sha, str) or not re.fullmatch(r"[0-9a-f]{40}", info.sha):
        raise ReleaseError("Hub target has no observable parent commit")
    receipt["hub_parent_commit"] = info.sha
    if no_overwrite and api.get_paths_info(
        repo_id=repo_id,
        paths=[p.path_in_repo for p in payloads],
        revision=info.sha,
        repo_type="dataset",
    ):
        # No mutation if any selected path already exists. Only an exact
        # existing release (including its provenance) is a successful replay.
        receipt["remote_objects"] = verify_remote(api, repo_id, info.sha, payloads)
        receipt["hub_verified_revision"] = info.sha
        receipt["status"] = "already_published_verified"
        return
    commit_verified_payloads(
        api, repo_id, manifest["release_id"], info.sha, payloads, payloads, receipt
    )


def commit_verified_payloads(
    api: HfApi,
    repo_id: str,
    release_id: str,
    parent: str,
    additions: list[Payload],
    all_payloads: list[Payload],
    receipt: dict[str, object],
) -> None:
    from huggingface_hub import CommitOperationAdd

    operations = [
        CommitOperationAdd(path_in_repo=p.path_in_repo, path_or_fileobj=p.content)
        for p in additions
    ]
    # The official client rehashes file inputs before upload. Check its view too.
    for payload, operation in zip(additions, operations, strict=True):
        if (
            operation.upload_info.size != payload.size_bytes
            or operation.upload_info.sha256.hex() != payload.sha256
        ):
            raise ReleaseError("publication input changed after validation")
    commit = api.create_commit(
        repo_id=repo_id,
        repo_type="dataset",
        revision="main",
        operations=operations,
        parent_commit=parent,
        commit_message=f"Publish source-bound atlas release {release_id}",
        num_threads=2,
    )
    receipt["hub_commit"] = commit.oid
    receipt["hub_commit_url"] = commit.commit_url
    receipt["remote_objects"] = verify_remote(api, repo_id, commit.oid, all_payloads)
    receipt["status"] = "published_verified"


def write_receipt(path: Path, receipt: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ReleaseError("receipt path must not be a symlink")
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--source-revision")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--fetch-sources", action="store_true")
    parser.add_argument("--no-overwrite", action="store_true")
    args = parser.parse_args(namespace=Arguments())
    started = time.monotonic()
    receipt: dict[str, object] = {
        "schema_version": 1,
        "mode": "upload" if args.upload else "dry_run",
        "status": "started",
        "started_at": datetime.now(UTC).isoformat(),
        "source_repository": REPOSITORY,
        "source_revision": args.source_revision,
    }
    receipt_safe = False
    try:
        manifest_path = local_path(args.manifest.absolute().parent, args.manifest.name)
        receipt_path = local_path(args.receipt.absolute().parent, args.receipt.name)
        protected = {
            manifest_path.resolve(),
            *(
                Path(__file__).resolve().parent / name
                for name in ("publisher.py", "pyproject.toml", "uv.lock")
            ),
        }
        if receipt_path.resolve() in protected:
            raise ReleaseError("receipt would overwrite a publication input")
        manifest_bytes = manifest_path.read_bytes()
        manifest = read_manifest(manifest_bytes)
        for obj in manifest["objects"]:
            if obj["kind"] == "metadata" or obj["kind"] == "retained_artifact":
                protected.add(local_path(args.root, obj["source_path"]).resolve())
            else:
                protected.add(local_path(args.data_root, obj["cache_path"]).resolve())
        if receipt_path.resolve() in protected:
            raise ReleaseError("receipt would overwrite a publication input")
        # Validation must identify every selected input before a failure receipt is safe.
        receipt_safe = True
        receipt.update(
            {
                "repo_id": manifest["repo_id"],
                "release_id": manifest["release_id"],
                "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            }
        )
        if args.upload:
            assert_source_checkout(args.root, args.manifest, manifest, args.source_revision)
        payloads = prepare(
            manifest,
            manifest_bytes,
            args.root,
            args.data_root,
            args.fetch_sources,
            args.source_revision,
        )
        receipt["local_objects"] = [
            {
                "path_in_repo": p.path_in_repo,
                "size_bytes": p.size_bytes,
                "sha256": p.sha256,
                "status": "verified",
            }
            for p in payloads
        ]
        receipt["status"] = "dry_run_verified"
        if args.upload:
            from huggingface_hub import HfApi

            publish(HfApi(), manifest, payloads, receipt, no_overwrite=args.no_overwrite)
        result = 0
    except Exception as exc:
        receipt["status"] = "failed"
        # Do not serialize arbitrary SDK/HTTP exceptions, which could include request details.
        failure: dict[str, object] = {
            "type": type(exc).__name__,
            "message": str(exc)
            if isinstance(exc, ReleaseError)
            else "operation failed; exception details withheld from public receipt",
        }
        receipt["failure"] = failure
        response = getattr(exc, "response", None)
        status_code: object = getattr(response, "status_code", None)
        if isinstance(status_code, int):
            failure["http_status"] = status_code
        result = 1
    receipt["completed_at"] = datetime.now(UTC).isoformat()
    receipt["elapsed_seconds"] = time.monotonic() - started
    receipt["python_version"] = sys.version.split()[0]
    if receipt_safe:
        write_receipt(args.receipt, receipt)
    print(
        json.dumps(
            {
                "status": receipt["status"],
                "verified_local_objects": len(cast(list[object], receipt.get("local_objects", []))),
                "verified_remote_objects": len(
                    cast(list[object], receipt.get("remote_objects", []))
                ),
            }
        )
    )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
