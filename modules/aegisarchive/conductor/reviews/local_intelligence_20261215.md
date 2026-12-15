# Local intelligence review decision

15 December 2026 · Local review of `9b0534b` and the changes committed as `5eb5caa`.

| Reviewer | Initial decision | After corrections | Remaining risk |
| --- | --- | --- | --- |
| Archive provider and evaluation reviewer | Hold for manifest drift and late request validation | Approve after the additional pause receipt check | Native measurements belong to the earlier model and adapter versions. |
| Integration and evidence reviewer | Hold for absent references, metadata attribution and recursion | Approve after the three fixes | Collection snapshots remain separate. A reader still needs to interpret each quote. |

The coordinator recommends archiving the [completed work](../archive/local_intelligence_20261209/review.md) locally and keeping hybrid retrieval as the default. Reranking raised evidence recall from 0.9487 to 0.9615 but reduced mean reciprocal rank from 0.8263 to 0.7725. Promoting it would trade early relevance for a small gain in recall on a single sampled domain.

The owner requested local archiving. These read-only reviews grant no hosted approval, model promotion, release or device acceptance.
