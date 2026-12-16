# Security policy

## Scope and contact

[Dylan Mordaunt][maintainer] maintains Rare Venomics. Report the affected
repository, exact Git revision and component. The public code supports research;
it is not a clinical decision system. No guaranteed support or response period
is declared for historical revisions or external data sources.

Use GitHub's [private vulnerability reporting form][private-report] for this
repository. Private reporting was verified enabled on 16 December 2026.
Provide sensitive details only in that private report. If GitHub's form is
unavailable, open an [issue][issues] asking only for a private security contact;
include no vulnerability details, proof of concept, logs or attachments there.

This repository follows the [shared security policy][shared-security] and
[GitHub coordinated disclosure guidance][disclosure]. Do not direct reports for
this project to another repository's advisory form unless the maintainer asks.

## Evidence and response

Provide a clear impact description, environment, exact revision and a minimal
safe demonstration using invented data. Distinguish observed effects from
assumptions. Remove secrets, participant records and unrelated source material.
The maintainer may confirm affected versions, request evidence, coordinate a
repair and agree on disclosure through the private thread. Response and repair
times depend on availability; no automatic acknowledgement or service guarantee
is implied.

Keep details private while coordinated disclosure is in progress. Credential
owners should revoke exposed credentials through the relevant provider;
removing a commit alone does not revoke them. Investigate only authorised
systems and data. Repository checks, source rights, private data handling and
scientific acceptance remain separate requirements.

## Maintenance and recovery

Code changes follow the [contribution guide](CONTRIBUTING.md), protected PR
checks and actual receiving evidence. The [assurance assessment][assurance]
records scope, limitations and the owner recovery procedure. A security finding
cannot be cleared by lowering a threshold or declaring an unavailable check to
have passed. Data releases retain their original identities; corrections use
new reviewed releases rather than rewriting accepted objects.

[maintainer]: https://github.com/edithatogo
[issues]: https://github.com/edithatogo/rare-venomics/issues
[shared-security]: https://github.com/edithatogo/.github/blob/main/SECURITY.md
[disclosure]: https://docs.github.com/en/code-security/concepts/vulnerability-reporting-and-management/coordinated-disclosure
[assurance]: research/security-assurance.md

[private-report]: https://github.com/edithatogo/rare-venomics/security/advisories/new
