// Use only the two invented Silver fixtures from reusable-silver-normalize.yml.
process QUALIFY_TABLES {
    tag "${kind}"

    input:
    tuple val(kind), path(qualifier), path(control)
    path identity

    output:
    path "${kind}.json"

    script:
    """
    # The shared source and runtime record participates in the deep cache key.
    test -s "${identity}"
    if grep -qx HELD "${control}"; then exit 42; fi
    sha256sum --strict --status -c "${control}" || exit 43
    python -I -B "${qualifier}" > "${kind}.json"
    """
}

process RECONCILE {
    // Never grant success to this attempt from an earlier comparison.
    cache false

    input:
    path results
    path reference

    output:
    path 'verified'

    script:
    """
    mkdir verified
    sha256sum methylation.json glycomics.json > verified/checks.sha256
    cmp -s "${reference}" verified/checks.sha256 || exit 44
    cp methylation.json glycomics.json verified/
    """
}

workflow {
    main:
    def source = "${projectDir}/../../research/qualification/silver-contracts-2026-12-19"
    def inputs = channel.of(
        tuple('methylation', file("${source}/qualify.py"), file('methylation.sha256')),
        tuple('glycomics', file("${source}/qualify_glycomics.py"), file('glycomics.sha256'))
    )
    results = QUALIFY_TABLES(inputs, file('identity.json'))
    checked = RECONCILE(results.collect(sort: true), file('reference.sha256'))

    publish:
    accepted = checked
}

output {
    accepted {
        mode 'copy'
    }
}
