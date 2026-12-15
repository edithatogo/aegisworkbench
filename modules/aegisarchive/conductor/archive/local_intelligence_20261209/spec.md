# Local intelligence specification

- AC1: Allow an explicitly selected, verified local reranker to reorder current scoped retrieval candidates. Refuse invalid results and changed source revisions.
- AC2: Return extractive source-linked summaries with exact revision, source field, offsets and digest; expose no-evidence abstention and do not claim entailment.
- AC3: Project only explicitly reviewed, revision-bound same-entity links without mutating source records.
- AC4: Compare declared resource budgets with existing model estimates and actual verified asset availability without starting or promoting models.
- AC5: Evaluate real embedding, reranking and extract fidelity against independently labelled public data, preserving dataset/model identity, per-case results and limitations.
