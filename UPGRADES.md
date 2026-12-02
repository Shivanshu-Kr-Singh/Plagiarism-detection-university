# Upgrades: scalable retrieval, collusion graphs, deep models and explainability

This document describes every algorithm added on top of the original hybrid engine (fingerprints + AST + Sentence-BERT), what each one fixes, how it behaves on real runs, and where it fails. All numbers come from runs on this repository's code with the real models. Where a number comes from a small hand-made test set, it says so.

## What was added

| Phase | Algorithm | File | On by default |
| --- | --- | --- | --- |
| 1 | MinHash + LSH candidate retrieval | `core/minhash_lsh.py` | yes (batch runs, classes above 25) |
| 1 | TF-IDF + LSA candidate ranking | `core/tfidf_lsa.py` | yes (batch runs, classes above 25) |
| 1 | DBSCAN clustering | `core/clustering.py` | yes (batch runs) |
| 2 | Weighted similarity graph | `core/similarity_graph.py` | yes |
| 2 | Louvain communities, source detection, copy chains | `core/collusion_detector.py` | yes |
| 3 | CodeBERT embeddings | `core/codebert_similarity.py` | **no** (`USE_CODEBERT`) |
| 3 | Siamese similarity head | `core/siamese_network.py` | **no** (not wired in) |
| 3 | Program Dependence Graph + graph network | `core/pdg_gnn.py` | **no** (`USE_GNN`) |
| 4 | Exact Shapley explanations | `core/explainer.py` | yes |
| all | Unified pipeline | `core/engine.py` | yes |

New dashboard tab: **Collusion Graph** (`frontend/src/components/CollusionGraph.js`) draws the similarity network with a force layout, lists suspected groups with their probable original and copy chain, and shows the Shapley explanation for any link.

New endpoints: `GET /api/graph/assignment/{id}/network`, `GET /api/graph/assignment/{id}/collusion`, `POST /api/explain/compare` (TA, Instructor and Admin only).

## System architecture after the upgrades

```mermaid
flowchart TB
    S["Submissions of one assignment"] --> P["Extract, normalise, fingerprint<br/>(once per document)"]
    P --> Q{"Class larger than 25?"}
    Q -- "no" --> ALL["All pairs"]
    Q -- "yes" --> LSH["MinHash LSH candidates<br/>(shared character shingles)"]
    Q -- "yes" --> LSA["TF-IDF + LSA neighbours<br/>(shared vocabulary)"]
    LSH --> U["Union of candidate pairs"]
    LSA --> U
    ALL --> C
    U --> C["Full comparison per candidate pair"]

    subgraph C["Full comparison"]
        FP["Winnowing fingerprints"]
        SEM["Semantic: CodeBERT (optional) or Sentence-BERT"]
        STR["Structure: AST, max with GNN (optional)"]
        FP --> SCORE
        SEM --> SCORE
        STR --> SCORE["Weighted score + semantic gate"]
    end

    C --> M["Pairwise similarities"]
    M --> G["SimilarityGraph (edges at 0.4 and above)"]
    G --> L["Louvain communities"]
    L --> CH["Copy chain<br/>(maximum spanning tree + timestamps)"]
    M --> SH["Exact Shapley explanation"]
    LSA --> DB["DBSCAN clusters"]
    CH --> R["API response / D3 graph"]
    SH --> R
    DB --> R
```

LSA is used only to *choose candidate pairs*, never to reject a pair after the fact (see "Design decisions that differ from the original brief").

---

## Phase 1: scalable similarity

### 1. MinHash + LSH (`core/minhash_lsh.py`)

**Problem it solves.** The old flow compared every new submission with every earlier one, running fingerprints, AST and embeddings on each pair. Comparing a whole class is `n(n-1)/2` full comparisons, which does not scale.

**Key insight.** The Jaccard similarity of two shingle sets can be estimated from short signatures. A MinHash signature keeps, for each of 128 hash functions, the minimum hash over the document's character 5-shingles. Two signatures agree at one position with probability equal to the sets' Jaccard similarity. LSH then cuts each signature into bands and hashes each band to a bucket. Two documents become candidates only if some band matches. The match probability `1 - (1 - s^r)^b` is an S-curve that is steep around the chosen threshold, so near-duplicates almost always collide while unrelated documents almost never do. Retrieving candidates costs a few bucket lookups per document instead of a scan of the whole class.

**Complexity.** Brute force: O(n^2) full comparisons. Indexing: O(n x num_perm x shingles). Querying: expected O(1) per document plus the result size. Memory: O(n x num_perm).

**Measured.** Synthetic class of 60 text submissions (54 independent plus 6 planted copies with 12 edited words each), real Sentence-BERT:

| Mode | Full comparisons | Planted copies found | Time |
| --- | --- | --- | --- |
| Every pair | 1770 | 6 of 6 | 1.3 s |
| LSH + LSA candidates | 152 | 6 of 6 | 0.4 s |

That is 91% fewer full comparisons. The set is synthetic and small, so treat it as a demonstration of the mechanism, not a benchmark.

**Limitations.**
- Character-shingle Jaccard cannot see a paraphrase. A pair with no shared wording will not collide, which is why LSA neighbours are added for prose.
- The signature is an estimate (error about 1/sqrt(num_perm)), and the LSH threshold is a soft boundary.
- It is a retrieval step only. After normalisation, unrelated programs share many 5-shingles, so MinHash is deliberately **not** mixed into the score.
- Classes of 25 or fewer skip pruning entirely: pruning can only lose true matches and saves little there.

### 2. TF-IDF + LSA (`core/tfidf_lsa.py`)

**Problem it solves.** LSH misses reworded text. LSA ranks documents by shared *vocabulary and topics*, which finds reworded copies that share few exact character sequences.

**Key insight.** TF-IDF weights words by how distinctive they are. A truncated SVD of the TF-IDF matrix keeps the strongest latent directions, so documents that use related words land near each other even when the words differ. After fitting once, each document is a ~100-number vector and a comparison is a dot product, orders of magnitude cheaper than a transformer forward pass.

**Complexity.** Fit: one sparse SVD over the corpus. Query: one sparse-times-dense product, then a matrix-vector product against the corpus.

**Limitations.** It only knows the vocabulary of the corpus it was fitted on, ignores word order, and needs a corpus. For these reasons it is never used to decide a pair is *different*. A pair with no overlap in vocabulary but the same meaning would be rejected by a hard LSA threshold, which is exactly the paraphrase case the semantic model exists for. It only adds candidates.

### 3. DBSCAN clustering (`core/clustering.py`)

**Problem it solves.** Pairwise scores do not show *groups*. Clustering finds sets of near-duplicate submissions and, importantly, labels everything else as noise.

**Key insight.** DBSCAN grows clusters from dense neighbourhoods. Unlike K-Means it needs no cluster count, it labels outliers (`-1`, i.e. original work) instead of forcing every point into a group, and it follows chains of neighbours so a copy-of-a-copy stays in one cluster. Distances use cosine, because the direction of an embedding carries the meaning.

**Complexity.** O(n^2) worst case for neighbourhood queries, O(n log n) with an index. In the pipeline it runs on the ~100-dimensional LSA vectors.

**Limitations.** `eps` is a sensitive parameter (default 0.35 cosine distance) and has not been tuned on real submissions. Clusters from topic similarity (a whole class answering the same question) can be large and benign.

---

## Phase 2: graph layer

### 4. Similarity graph (`core/similarity_graph.py`)

Nodes are submissions, weighted undirected edges are similarities at or above a threshold (0.4). `to_dict()` produces `{nodes, edges}` for D3.js or Cytoscape.js. The exact JSON contract for the frontend is documented at the top of `api/routes_graph.py`.

### 5. Collusion detection (`core/collusion_detector.py`)

**Problem it solves.** A list of similar pairs hides the structure. If A, B and C all copied each other, the report shows three unrelated-looking rows. It also does not say *who* copied from whom.

**Key insight.** Three steps:
1. **Louvain communities.** Louvain greedily moves nodes between groups to maximise modularity (edge density inside groups compared with a random graph of the same degrees), then collapses groups and repeats. Densely connected submissions end up together, with no group count chosen in advance. It runs on weighted edges and with a fixed seed, so results are reproducible. NetworkX ships it, so no extra package is needed.
2. **Source detection.** Within a group, the earliest submission is the probable original.
3. **Copy chain.** The edges kept are a **maximum** spanning tree by similarity (a minimum spanning tree over distance `1 - similarity`). A spanning tree is the smallest set of links that still connects the group, and choosing the strongest ones attaches each copy to the document it resembles most instead of to every other copy. Each edge is then directed from the earlier to the later submission.

> Note: a *minimum* spanning tree on raw similarity weights would keep the *weakest* links. The brief's wording ("minimum spanning tree on the similarity subgraph") has to be read as minimum over distance.

**Complexity.** Louvain: roughly O(E log n) in practice. Spanning tree: O(E log E).

**Measured.** On the seeded database (assignment 17), the stored 100% pair is returned as one HIGH-risk group with submission 63 as the source. The unit tests cover a 3-clique, tie-breaking, orientation and the risk levels.

**Limitations.**
- Timestamps are evidence, not proof. The earliest submitter may have shared a draft, or may simply have submitted first. Reports should say "probable".
- Louvain has a resolution limit and can merge small groups that sit next to a large one.
- Edge direction is only as good as the clocks. Equal timestamps are broken by ID.
- Risk level is a heuristic over group size and mean similarity, not a calibrated probability.

---

## Phase 3: deep learning (optional)

These three components are implemented, tested and **off by default**, because their value is not yet established on real data. That is a deliberate choice and is stated plainly here so the repository does not claim more than it has measured.

### 6. CodeBERT (`core/codebert_similarity.py`)

**Problem it solves.** A model trained on prose treats code as text. CodeBERT was pre-trained on code and documentation pairs, splits identifiers into sub-words and models how code tokens relate.

**What was found.** Raw mean-pooled CodeBERT vectors are nearly useless as a similarity score. On five hand-made Python cases and two C++ cases the raw cosine was **0.98 for unrelated programs and 0.999 for copies**, a gap far too narrow to use. The embedding space is anisotropic: all code embeddings share a large common component. Subtracting the mean embedding of a small reference set removes it:

| Case | Raw cosine | Centred cosine |
| --- | --- | --- |
| Identical | 1.00 | 1.00 |
| Renamed variables | 1.00 | 1.00 |
| Functions reordered | 1.00 | 0.99 |
| Different algorithm, same task | 1.00 | 0.94 |
| Unrelated Python | 0.98 | 0.64 |
| Unrelated C++ | 0.99 | 0.70 |

The comparator centres embeddings and rescales with a baseline of 0.65 (`CODEBERT_COSINE_BASELINE`). Long files are split into 512-token chunks and the chunk vectors averaged by token count.

**Limitations.** The baseline comes from seven cases and must be re-measured on real submissions before it is trusted. The first use downloads about 500 MB. Even after centring, a different algorithm for the same task scores 0.94 raw, close to a copy, so it is not a substitute for structural analysis. CPU inference is slow for large classes.

### 7. Siamese network (`core/siamese_network.py`)

**Problem it solves.** The scoring weights are fixed by hand. A small trainable head on top of frozen embeddings can learn what "similar" means *for this institution* (shared starter code, common boilerplate) from instructors' decisions.

**The self-improving loop.**
1. The engine flags a suspicious pair.
2. An instructor confirms or rejects the flag.
3. Confirmed pairs become positive examples, rejected pairs negative ones.
4. The network is retrained periodically on the collected pairs.
5. Future scores adapt to this cohort's patterns, so false positives from shared material fall over time.

Two weight-sharing branches (`Linear(768) -> ReLU -> Dropout(0.2) -> Linear(256) -> L2-normalise`) map each embedding to a unit vector; the cosine of the two outputs is the similarity. Training uses a contrastive loss: positives are pulled to cosine 1 and negatives pushed below a margin.

**Status and limitations.** Trained on synthetic separable data in the tests it reaches above 90% accuracy and separates unseen pairs; that only shows the training code works. It is **not connected to the database**: no code collects instructor decisions yet, and an untrained network's output is meaningless (`is_trained` reports it). It also needs hundreds of labelled pairs to be useful, and a feedback loop can entrench its own mistakes if instructors mostly confirm what it flags.

### 8. Program Dependence Graph + GNN (`core/pdg_gnn.py`)

**Problem it solves.** An AST records syntax. A Program Dependence Graph records which statements control which and which statement uses a value produced by which, so programs with different names, different loop forms or reordered independent statements get similar graphs.

**Key insight and an honest result.** The PDG builder (control and data-dependency edges, with approximations documented in the module) works well and is covered by tests. The graph network on top has **no trained weights**. Measured on five hand-made cases, plain cosine of its embeddings scored every pair 0.95 or higher, including unrelated programs, so it separated nothing. Centring on a set of reference programs (the same fix as for CodeBERT) and rescaling gave:

| Case | AST | GNN (centred, seeds 0 to 2) |
| --- | --- | --- |
| Identical / renamed / reordered | 1.00 | 1.00 |
| Different algorithm, same task | 0.72 | 0.78 to 0.83 |
| Unrelated program | 0.17 | 0.00 to 0.12 |

It then tracks the AST signal closely on these cases, which makes it a plausible second opinion but not a proven improvement. It is combined as `max(AST, GNN)`, which can only raise a score, so keep it off unless you have validated it on your own data.

Dense graph convolutions in plain PyTorch are used instead of PyTorch Geometric. Student PDGs have tens of nodes, so the maths is identical, and PyG's heavy, version-sensitive install is avoided.

**Limitations.** Python only. Method calls are treated as definitions of their receiver, loops have no back-edges, and the baseline (0.6) was tuned on five cases. A real gain needs training on labelled pairs.

---

## Phase 4: explainability

### 9. Exact Shapley explanations (`core/explainer.py`)

**Problem it solves.** A plagiarism score alone is not defensible in a disciplinary hearing. The explanation says *which* signals produced the score, in a form an instructor can show a student.

**Key insight.** The final score is a function `f(semantic, fingerprint, ast)`. A Shapley value is a feature's average marginal contribution over every order in which the features could be switched on, measured against a reference of typical unrelated submissions. With three features there are only eight subsets, so the values are computed **exactly** by enumeration. That is deterministic and instant, and it removes the sampling noise, background-set cost and dependency of `shap.KernelExplainer`, which approximates the same quantity. The values satisfy additivity (`base_value + sum(contributions) == final_score`), which is tested.

**Why not simply show the score breakdown.** The breakdown shows the weighted terms `0.5 x ast`, but the score is not a plain sum: the semantic gate zeroes a term depending on the *other* features, and the result is clipped at 1.0. Shapley values attribute through those interactions and measure each signal against what an unrelated pair would have scored, so "this feature raised the score by X relative to a normal unrelated pair" is a defensible statement and a bare weighted term is not.

**Dominant signal.** `EXACT_COPY` when fingerprint overlap is at least 50%, otherwise the feature carrying at least 40% of the positive contribution (`STRUCTURAL_COPY`, `PARAPHRASE`), else `MIXED`, and `ORIGINAL` below the Medium threshold. Shares are used instead of absolute values because no feature can contribute more than its weight, so a fixed cut-off like 0.4 would leave almost every real case unclassified. While validating on real text, a near-verbatim pair (71% literal overlap, 100% semantic) was first labelled "paraphrase"; the rule above was added so literal overlap always wins and the wording was softened (see the limits below).

**Limitations.**
- It explains the *formula*, not the documents. It cannot say which passages match; the HTML report does that.
- The reference point is a default constant (or a background set you supply). Contributions change if the reference changes.
- The text is rule-based. "Consistent with paraphrasing" is an observation about the signal pattern, not a finding of intent. The wording says "can result from" for that reason.

---

## Unified engine (`core/engine.py`)

`PlagiarismEngine(EngineConfig)` runs one pipeline: extract, normalise, fingerprint, semantic score (CodeBERT or Sentence-BERT), structural score (AST, optionally max with GNN), weighted formula with the semantic gate, then a Shapley explanation. `compare()` returns a `ComparisonResult` dataclass. `compare_assignment_batch()` runs candidate retrieval, full comparison, graph building, Louvain and clustering and returns a `BatchResult`. `compare_two_files()` still returns the percentage-string dictionary the API and report generator use, so existing code is unchanged.

### Design decisions that differ from the original brief

| Brief | What was built | Why |
| --- | --- | --- |
| LSA similarity below 0.1 returns score 0 | LSA only adds candidate pairs in batch runs; no early exit in pairwise comparison | A pair has no corpus to fit LSA on, and a low TF-IDF score is exactly what a paraphrase looks like. A hard cut would remove the cases the semantic model is for. |
| `max(fingerprint, MinHash)` as the fingerprint signal | MinHash only retrieves candidates | After identifier normalisation unrelated programs share many 5-shingles, so it would raise false positives. |
| `shap.KernelExplainer` | Exact Shapley by enumeration | Three features: exact, deterministic, no dependency. |
| `python-louvain` and `community==1.0.0b1` | `networkx.algorithms.community.louvain_communities` | `community==1.0.0b1` is an unrelated package. NetworkX has Louvain built in. |
| Minimum spanning tree of similarity | Minimum spanning tree of `1 - similarity` | The minimum over raw similarity would keep the weakest links. |
| PyTorch Geometric | Dense GCN in PyTorch | Same maths at this graph size, no fragile dependency. |
| Fixed absolute SHAP cut-offs (0.4) | Share of positive contribution | No feature can exceed its weight (0.5), so absolute cut-offs classify almost nothing. |
| Pinned `numpy==1.26.4`, `torch==2.4.1`, `scikit-learn==1.5.2` | Versions tested together on Python 3.12 | The old pins conflict with the project's existing stack. |
| Graph endpoint runs the engine on all pairs | Reads stored similarity reports; `?recompute=true` re-runs the engine | The background job already computed every pair; recomputing on each page load would be slow. |

---

## Interview talking points

**1. Why MinHash instead of brute-force pairwise comparison?**
Brute force needs `n(n-1)/2` full comparisons, and each one runs expensive models. MinHash compresses each document's shingle set into 128 numbers whose agreement rate estimates Jaccard similarity, so the estimate costs O(128) regardless of document size. Combined with LSH it avoids the pairwise scan altogether. On a 60-document test it cut 1770 comparisons to 152 and still found all 6 planted copies. I would add that it is only a retrieval step: I do not use it as a score, because after identifier normalisation unrelated programs share many 5-grams.

**2. What is LSH and why does it preserve similarity?**
LSH is hashing designed so that similar items collide. For MinHash, each signature is cut into `b` bands of `r` rows and each band is hashed into a bucket. Two documents are candidates if any band matches. If their Jaccard similarity is `s`, one band matches with probability `s^r`, so some band matches with probability `1 - (1 - s^r)^b`. That curve is an S-shape: near zero for low `s`, near one for high `s`, with a steep transition at a threshold set by `b` and `r`. So collisions are driven by similarity, and the threshold can be tuned. The cost is false negatives near the threshold and false positives that the full comparison then removes.

**3. Why DBSCAN over K-Means for clustering submissions?**
Three reasons that all come from the problem. I do not know how many groups of copied work exist, and K-Means needs `k` up front. Most submissions are original, and K-Means would force each one into some cluster, while DBSCAN labels them noise, which is the answer I want. And copying forms chains (A to B to C), not round blobs, and DBSCAN follows density through chains. The costs are sensitivity to `eps` and trouble when densities vary a lot. I use cosine distance because embedding direction carries meaning.

**4. How does Louvain community detection work?**
Louvain maximises modularity: the fraction of edge weight inside groups minus what a random graph with the same degrees would put there. Phase one moves each node to the neighbouring community that raises modularity most, until no move helps. Phase two collapses each community into a single node and repeats on the smaller graph. It is fast and needs no group count. The caveats are a resolution limit (small groups can merge into a neighbouring large one) and non-determinism, which I handle with a fixed seed. For collusion it fits because groups of students who copied from each other are exactly dense subgraphs.

**5. Why is a spanning tree useful for finding copy chains?**
In a group of five similar submissions every pair has a similarity score, giving ten edges, but the real copying probably happened in four steps. A spanning tree is the smallest set of edges that connects the group, and choosing the maximum-similarity one (a minimum tree over `1 - similarity`) attaches each submission to the one it resembles most. That is the simplest explanation of the structure. Then I direct each edge from the earlier to the later timestamp, which turns "these are alike" into "this was probably copied from that". Both parts are heuristics: the tree assumes copying follows the strongest similarity, and timestamps show submission order, not authorship. I describe the output as the "probable" chain.

**6. What does CodeBERT understand that general transformers don't?**
It was pre-trained on code paired with documentation across several languages, so it knows identifier sub-word structure, syntax and the link between a function's code and what it does. A prose model sees `for i in range(n)` as a few odd words. The honest part is that the raw base model is not a similarity model. I measured raw cosines of 0.98 for unrelated programs and 0.999 for copies, because all its embeddings share a large common component. Centring on a reference set brought unrelated code down to about 0.64 while copies stayed at 1.0. So it can help, but only with calibration, and the calibration constant should be re-measured on real data.

**7. What is a Siamese network and why does it improve over time?**
It is one network applied to both inputs with shared weights, so each input is mapped into the same space and the distance between the outputs is the similarity. Training with a contrastive loss pulls known copies together and pushes known originals apart. It improves because the labels come from instructors: each confirmed or rejected flag is a new training example, so the model learns what counts as similar in this institution, such as common starter code. I would be clear that in this repository the training code and the model exist but the feedback collection is not wired up yet, so it is off by default, and that such a loop needs enough labels to avoid reinforcing its own mistakes.

**8. Why do we need SHAP when we can show the score breakdown?**
The score is not a plain sum of visible terms. The semantic gate switches the semantic term off depending on the other two signals, the total is clipped at 1.0, and the weights apply to features that are correlated. Showing `0.5 x ast + ...` misrepresents that. A Shapley value attributes the score through those interactions and measures each signal against what a typical unrelated pair would score, so I can say "fingerprint overlap raised the score by this much compared with an ordinary pair". With three features I compute it exactly by enumerating all eight subsets, which is deterministic, with no sampling. It also satisfies additivity, which I test. What it does not do is point at the matching passages or prove intent, so the explanation is evidence for a human decision, not a verdict.
