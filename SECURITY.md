# Security policy

## Scope and contact

[Dylan Mordaunt][maintainer] maintains Rare Venomics. Report the affected
repository, exact Git revision and component. The public code supports research;
it is not a clinical decision system. No guaranteed support or response period
is declared for historical revisions or external data sources.

Use this repository's **Security** tab and **Report a vulnerability** when that
option is available. This document does not establish that GitHub private
vulnerability reporting is enabled. If the option is unavailable, open an
[issue][issues] asking only for a private security contact. Do not include the
vulnerability, affected component, proof of concept, logs or attachments in
that public request. Wait for a private route before sharing details.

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
