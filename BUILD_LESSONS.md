# Build lessons: the artefact is the only evidence

Three failures on 14 December 2026, all of the same class: a build that reported success while
the product did not change. Written down because each one cost a deploy and each one was
invisible from the build's own output.

## 1. A grep guard typed from memory (3.5.399, first attempt)

The Dockerfile guarded two patches with `grep -c "fix21"` and `grep -c "fix22"`. Those strings
are not in the patches; the markers they actually write are `_CATALOG_DEDUPE` and
`_VIDEO_PRICE`. Both guards returned 0, `grep` exited non-zero, the step failed, and the build
stopped. A guard must be a string copied out of the patch, never one typed from what the patch
is called.

## 2. A patch run that reported rc=2 for every patch (design replay, first attempt)

The design patches take the target file as `argv[1]`, not through `OMEGA_API`. The replay passed
only the environment, so all 21 patches printed their usage line, exited 2, and applied nothing.
Read as a summary it looked like a clean run. The count is the evidence: 0 applied is a failure
even when the process exits 0.

## 3. A multi-line RUN truncated to its first line (3.5.407, first attempt)

`Dockerfile.step` files are multi-line RUNs with backslash continuations:

    RUN curl -fsSL ".../fix28_date_recall_article.py" -o /tmp/fix28_date_recall_article.py \
     && cd /app && python /tmp/fix28_date_recall_article.py \
     && python -c "import ast; ..." \
     && grep -c "_def_strip" omega/api.py

Extracting only lines that start with `RUN ` keeps the curl and drops the python. The image then
downloads the patch, never applies it, and the build is green because every remaining command in
the truncated line succeeded. The deploy goes live and `/health` still reports the previous
version. Copy the whole block, and prove the change landed by reading the built layer:

    tar tzf last-layer.tgz | head        # what the layer actually changed
    grep -n '^VERSION' app/omega/api.py  # what the artefact actually says

## The rule

A deploy is green only when `/health` reports the new version AND `/ready` is true. A patch is
applied only when the built artefact contains the string it adds. Neither the exit code, nor the
step log, nor a summary line is evidence of anything.
