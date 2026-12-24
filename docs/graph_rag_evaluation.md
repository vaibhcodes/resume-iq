# ResumeIQ — Knowledge Graph & Multi-Hop Retrieval Evaluation

## Methodology

ResumeIQ implements a lightweight, user-isolated **NetworkX (`MultiDiGraph`)** knowledge graph in [knowledge_graph.py](file:///d:/resume-iq/app/graph/knowledge_graph.py) — no external graph database is required at personal-resume scale.

### Schema & Provenance
- **Node Types (`NodeType`):** `CANDIDATE`, `EDUCATION`, `INTERNSHIP`, `PROJECT`, `TECHNOLOGY`, `TECHNICAL_SKILL`, `ACHIEVEMENT`, `EVIDENCE_DOCUMENT`, `JOB_REQUIREMENT`.
- **Edge Types (`EdgeType`):** `CANDIDATE_HAS_EDUCATION`, `CANDIDATE_COMPLETED_INTERNSHIP`, `CANDIDATE_OWNS_PROJECT`, `PROJECT_USES_SKILL`, `INTERNSHIP_DEMONSTRATES_SKILL`, `TECHNOLOGY_IMPLEMENTS_SKILL`, `DOCUMENT_SUPPORTS_CLAIM`, `REQUIREMENT_EXPECTS_SKILL`, `ACHIEVEMENT_BELONGS_TO_PROJECT`.
- Every edge stores `EdgeProvenance`: `user_id`, `evidence_id`, `source_name`, `page_number`, `snippet`, and `confidence`.
- Cross-user edges are rejected with `ValueError` to preserve strict `user_id` isolation.
- Bounded BFS traversal (`traverse_multi_hop`, default `max_hops=4`) avoids walking through unrelated `JOB_REQUIREMENT` nodes to prevent false cross-requirement hops.

### Why This Qualifies as Graph-Assisted Retrieval (GraphRAG)
[graph_retriever.py](file:///d:/resume-iq/app/graph/graph_retriever.py) sets `graph_used=True` **only** when multi-hop graph traversal actually returns `GraphPathEvidence` chains backed by indexed `EvidenceChunk` records and appends them under `GRAPH EVIDENCE CHAINS:` in `formatted_context`.

### Multi-Hop Example Tested
`PyTorch (JOB_REQUIREMENT)` → `PyTorch (TECHNICAL_SKILL)` ← `ResNet-18 (TECHNOLOGY)` ← `Retinal Disease Detection (PROJECT)` ← `resnet18_experiment_log.md (EVIDENCE_DOCUMENT)`  
Both `training_notebook_readme.md` (linking ResNet-18 to PyTorch) and `resnet18_experiment_log.md` (linking ResNet-18 to Retinal Disease Detection & 0.91 AUC) are retrieved together.

## Reproducible Experiment

```powershell
python -m evaluation.evaluate_graph_rag
```

Dataset: [graph_dataset.json](file:///d:/resume-iq/evaluation/graph_dataset.json) (`22` nodes, `17` edges, `8` synthetic docs, `4` multi-hop queries with explicit `required_doc_ids` and `forbidden_doc_ids`).  
Raw output: [graph_rag_evaluation_summary.json](file:///d:/resume-iq/results/graph_rag_evaluation_summary.json).

## Actual Results (`top_k=3`)

Environment backends: `deterministic_hashed_ngram` + `numpy_exact_cosine` (`sentence-transformers` and `faiss` not installed in global Python 3.14).

| Strategy | Recall@3 | MRR | Evidence Completeness | False Association Rate | Graph Used Rate | Median / P95 Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. `dense`** | `0.5000` | `0.6667` | `0.0000` | `0.7500` | `0.00` | `0.258 / 0.381` |
| **2. `hybrid`** | `0.6250` | `0.8750` | `0.2500` | `0.7500` | `0.00` | `0.364 / 0.427` |
| **3. `graph_assisted`** | **`1.0000`** | **`1.0000`** | **`1.0000`** | **`0.5000`** | **`1.00`** | `0.426 / 0.586` |

## Discussion & Limitations

1. **Multi-hop gain is real and large:** Dense retrieval recovered `0/4` complete two-document evidence chains (`0.0000`), hybrid recovered `1/4` (`0.2500`), and graph-assisted retrieval recovered **`4/4` (`1.0000`)** with **`1.0000` MRR** at only **`+0.062 ms`** median latency overhead over hybrid.
2. **Why `false_association_rate` remained `0.50` in `graph_assisted`:** Each multi-hop query had `2` required documents, and because `top_k=3` always backfills the 3rd slot from `hybrid_hits`, an unrelated distractor filled slot 3 on 2 of 4 queries. Adding a minimum confidence threshold on hybrid backfill (or dynamic `top_k`) would eliminate those leftover false associations.
3. **Graph construction cost:** The evaluation graph is explicitly structured from synthetic provenance records. Automated entity/relation extraction from arbitrary noisy PDFs introduces extraction errors that can create false graph edges unless gated by human confirmation or high-precision parsers.
4. **Embedding backend caveat:** Re-running with `sentence-transformers` (`all-MiniLM-L6-v2`) will test whether neural dense retrieval closes part of the gap on paraphrased multi-hop queries.
