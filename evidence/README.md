<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# evidence/

The files the rest of the repository cites as proof: what the tests and measurements gave, notes, and a few pins the tools
keep. A file is here because something cites it. The tests themselves are in [probes/](../probes/README.md); a page names a script that ran once with the commit that has it,
as in `x.py@3934b4f4d`.

A file that nothing current cites any more is removed. Old notes name such a file with the last commit that has it:
`evidence/<name>@<commit>`, or a link to it on GitHub. A bare name in an old note that is not in this directory is in
[the tree of that commit](https://github.com/andete/zerobas/tree/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence).

New output does not land here. Probes and tools write to `scratch/`, which git ignores; a run that is cited
is moved here and committed together with the citation.

The files are kept as the exact bytes that were cited, so they are never edited afterwards. That is why
paths inside them name this directory by its former name, `scratchpad/`: read `scratchpad/X` as
`evidence/X`. Only the line `# command:` at the top is kept right, so that the command still works.
