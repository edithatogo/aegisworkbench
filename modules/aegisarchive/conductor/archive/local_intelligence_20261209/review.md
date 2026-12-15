# Review Report: Local intelligence and held-out evaluation

## Summary

Both reviewers approved local closure after the corrections in `5eb5caa`. The change keeps hybrid retrieval as the default. The public benchmark measures the earlier native run at `9475525`. This review recomputed the results from saved rankings and independent labels without starting a model.

## Verification Checks

- [x] **Plan Compliance** T1–T3 cover [AC1–AC5](spec.md). The [Workbench plan](../../../../../conductor/plan.md) retains broader evaluation and device qualification.
- [x] **Style Compliance** The changes reuse Archive's provider, Knowledge's active revisions and Workbench's file and digest checks. They add no runtime dependency.
- [x] **New Tests** Five [local intelligence tests](../../../../../tests/test_local_intelligence.py) and two [checkpoint tests](../../../../../tests/test_scifact_benchmark.py) cover the review findings.
- [x] **Test Coverage** Cases include changed model bytes, an inconsistent package inventory, invalid queries and thresholds, missing and malformed references, mixed link origins, a descending chain of 1,000 links and changed checkpoint content.
- [x] **Test Results** Python 3.15.3 passed 12 local intelligence, four benchmark and 15 Archive adapter tests. Archive ran 405 Python tests with 15 skips, 19 station tests and 129 JavaScript tests. The full Workbench suite passed 73 tests, including the cross-module journey. The Windows command interpreter test was skipped on macOS. Three CLI help commands, three profiles, the leak gate, compilation, workflow lint and all three neural asset and adapter pins passed. Test counts overlap across suites.

## Findings

Locations below refer to the reviewed starting revision `9b0534b`.

### High — providers could use a different manifest after verification

- **Files** `workbench.py` lines 372–403 and 559–572, `portable/intelligence.py` lines 36–42 and `scripts/benchmark_scifact.py` line 200.
- **Context** Replacing the manifest after verification changed the reported model digest. A later provider could validate replacement files against that newer manifest.
- **Suggestion applied** Compare the verifier's inventory with the approved bytes. Use one frozen manifest snapshot for inventory, providers and benchmark attribution. The standalone Archive path still works. Every selected asset is checked before use. The changed adapter fingerprint requires explicit re-embedding before hybrid search on an old index.

```diff
-    return manifest, fingerprint
+    return archive_import('intelligence').ManifestSnapshot(manifest, content), fingerprint
```

### Medium — invalid reranking input reached provider startup

- **File** `workbench.py` lines 516–522 and 555–572.
- **Context** Blank or overlong queries and invalid thresholds could reach model selection before rejection.
- **Suggestion applied** Check request values before bundle verification and at the direct candidate API.

```diff
+    validate_rerank_request(query,min_score)
```

### High — absent evidence could pass a reviewed link check

- **File** `workbench.py` lines 640–651.
- **Context** A missing ID returned the same null value as an invalid submitted revision. The link could expand the result or break entity projection.
- **Suggestion applied** Require a mapping with nonempty string fields, a selected node and an exact current revision for the source, target and evidence.

```diff
-            if not isinstance(ref,dict) or set(ref)!={'id','revision'} or nodes.get(ref['id'],{}).get('revision')!=ref['revision']:
+            if (not isinstance(ref,dict) or set(ref)!={'id','revision'}
+                    or any(not isinstance(value,str) or not value.strip() for value in ref.values())
+                    or ref['id'] not in nodes or nodes[ref['id']]['revision']!=ref['revision']):
```

### High — metadata appeared as reviewed evidence

- **File** `extensions.py` lines 50–78.
- **Context** An imported `same_entity` edge appeared in `reviewed_links` without an approved assertion.
- **Suggestion applied** Keep metadata available for context in `source_links`. Reserve `reviewed_links` and reviewed identity projection for assertions from the selected manifest.

```diff
+                if link['basis']=='explicit_reviewed_manifest':reviewed.append(link)
+                else:source_links.append(link)
```

### Medium — a permitted chain exceeded the recursion limit

- **File** `extensions.py` lines 89–92.
- **Context** A descending chain at the 1,000-link limit raised a recursion error.
- **Suggestion applied** Walk parent pointers iteratively. The regression confirms all 1,001 members and 1,000 evidence references survive in one group.

```diff
-        if parent[item]!=item:parent[item]=find(parent[item])
+        while parent[item]!=item:
+            parent[item]=parent[parent[item]]
+            item=parent[item]
```

### High — checkpoint digests could describe different saved results

- **File** `scripts/benchmark_scifact.py` lines 35–45, 166–169 and 202–204.
- **Context** The runner could parse different bytes after checking a path. A changed prefix could also receive a valid pause digest.
- **Suggestion applied** Hash the bytes parsed on resume. Verify saved rows against memory at pause and completion. A rehearsal using the public subset and synthetic providers paused at one case, resumed to two and refused an altered prefix without issuing a report.

```diff
-        entries=[json.loads(line) for line in f]
+    entries=[json.loads(line) for line in content.splitlines()]
+    if w.canonical_hash(saved)!=w.canonical_hash(rows):
+        raise ValueError('journal_results_changed')
```

## Evidence and decision

The [public receipt](../../../../../conductor/evaluations/2026-12-09-scifact-summary.json), external detailed report and checkpoint matched the original digests. A separate calculation checked both public archives, the historical model fingerprint, all 2,000 selected record revisions, rankings for 131 queries across three methods, 136 cited pairs, 81 annotated pairs and all extract and retrieval totals. Of 78 evidence-labelled queries, reranking lowered reciprocal rank in 18 and recall in one. All 131 quotes matched source offsets. Only 14 matched complete single-sentence rationales.

The [panel decision](../../reviews/local_intelligence_20261215.md) supports local archiving. Factual interpretation, calibrated abstention, wider domains, accelerator budgets, portable runtimes and target devices remain separate. No records were merged and no provider was promoted. To roll back T3, revert its archive and evidence commits in reverse order, then revert `5eb5caa`. The previous local baseline is `9b0534b`.
