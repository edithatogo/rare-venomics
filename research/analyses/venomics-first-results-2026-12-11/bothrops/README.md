# First Bothrops animal and linked analyses

This package implements the two questions selected by the received
[animal qualification](../../../qualification/venomics-designs-2026-12-11/v02/README.md)
and [linked qualification](../../../qualification/venomics-designs-2026-12-11/joint/README.md).
The [N1 protocol](n1.json) fixes the source bytes, units, complete families,
outcome, numerical conventions and interpretation before new effects are run.
The integrator binds it to an immutable commit after independent method review.

## Animal question

Describe observed spectral profiles among 14 individual culprit snakes.
Use all 11 protein families, combining the three SVMP subclasses once, and
retain the 13 disjoint source groups as secondary resolution. For each animal,
divide each signal by that profile's sum. These quantities are shares of
normalised spectral signal, not venom mass fractions or delivered doses.

Report every family's median, quartiles, range and zero count, together with
the distribution of all 91 pairwise Hellinger distances. Those distances are
dependent descriptions of 14 snakes. Repeat the complete animal summaries for
the exclusive-unique measurement representation without selecting whichever
representation appears more variable. There is no qualified animal age, sex,
genotype or environmental comparison in this deposit.

## Linked question

Compare all 13 disjoint total-spectral groups against the recorded binary
unclottable-blood observation at admission: eight positive and six negative
patients. Preserve that source definition; there is no independently confirmed
VICC diagnosis or treatment-effect endpoint here.

The effect is the rank-biserial association, with positive values indicating
greater spectral share among source-positive cases. Exact rational source
shares preserve ties. The two-sided statistic is the absolute deviation of
doubled Mann–Whitney U from its null centre. All 3,003 fixed-size label
allocations are enumerated, including the observed allocation; probabilities
are adjusted with Holm across all 13 groups. This explicitly selected absolute
extremeness convention is distinct from doubling the smaller tail when the
conditional distribution is asymmetric.

Every one of the 14 omitted-pair runs repeats the complete 13-group analysis.
They describe influence and do not provide independent validation. Exclusive
unique signal is an animal-only sensitivity in this protocol; there is no
second joint testing family. Other clinical outcomes remain descriptive.

## Source and claim limits

The captive Control has conflicting pooled-versus-single-animal descriptions
and is excluded. The same 14 snakes support both questions, so the streams
cannot validate one another. The selected patients, unknown delivered doses,
collection conditions and technical effects prevent population or causal
interpretation. Exact conditional probabilities additionally assume label
exchangeability, which is not established by an observational source.

The [original 2020 study](https://doi.org/10.1371/journal.pntd.0008299) already
reports these measurements and clinical correlations. The dated
[search refresh](n1-searches.json) and [indexed search responses](n1-europepmc.json)
retain new related records, incomplete pages and API timeouts. This is a
reproducibility benchmark with different frozen inferential conventions, not
an independent cohort or an exact rerun of unpublished original code.

## Implementation and qualification

The consumer reuses the repository's bounded XLSX reader and the received
animal and clinical source dictionaries. The additional calculation uses only
Python's standard library. Synthetic qualification compares the rank-based
enumerator against an independent Cartesian-label, pair-count implementation,
plus exact null, complete separation, tied, order and composition examples.
No source-supplied scripts or spreadsheet formulas are executed.

After frozen-protocol and method admission, the fixed hosted consumer runs:

```sh
python scripts/venomics_bothrops_results.py \
  --source-root /path/to/four-received-bothrops-originals \
  --frozen-protocol-sha256 <immutable-n1-sha256> \
  --out /path/to/aggregate-results.json \
  --private-output /path/outside/checkout/labelled-working-tables
```

The optional private directory retains labelled profiles and every complete
omission family. Public output contains complete family aggregates, exact
probability counts, adjusted probabilities and omission ranges/counts.
The source and result hashes preserve the distinction between calculation,
independent scientific review and publication through the trusted publisher.
