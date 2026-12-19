# meth-qc provenance and licence

Copyright (C) 2026 Rare-Venomics contributors.

The MethylAid-compatible summary semantics in this crate were adapted on
19 December 2026 from MethylAid 1.44.0, revision
`b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2`. This is a newly authored Rust
implementation with named input validation, a standalone fixture example and
tests. It is not the original MethylAid package, and its supported boundary
is narrower than that package.

The upstream [DESCRIPTION][description] identifies Maarten van Iterson as
author/creator, with Elmar Tobi, Roderick Slieker, Wouter den Hollander,
Rene Luijk and Bas Heijmans as contributors, and declares GPL (>= 2).
The adapted method references are `R/summarizedData.R` (`as.background`),
`R/filterControlPlots.R` (`rotateData`), `R/util.R` (`prepareData`),
`R/summarization.R` (`DPfreq`) and `R/summarizeControls.R` (the native
M/U median boundary). Their exact Git blob identities are in
[the method contract][contract].

All files under this crate use GPL-2.0-or-later. They may be redistributed
and modified under version 2 of the GNU General Public License, or, at the
recipient's option, any later version. They are provided without warranty,
including the implied warranties of merchantability or fitness for a
particular purpose. See [LICENSE](LICENSE) for the complete terms.

The fixture contains invented intermediate numbers and artificial assay/
control labels. It contains no patient data or redistributed array manifest.
The native oracle executes original MethylAid in a separate reference process;
its successful execution would qualify only the declared scalar boundary.
No GPL source has been placed in the existing Apache crates, and no original
upstream source notice has been removed. This records the conservative
implementation licence disposition, not a claim about every future combined
distribution.

[description]: https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/DESCRIPTION
[contract]: ../../../../research/contracts/meth-qc-summary-v1.json
