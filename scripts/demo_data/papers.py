# ruff: noqa: E501
"""Generate a class of mock research papers with controlled overlap.

Fifty students write one short paper each on one of five topics. Within a topic,
the first student writes an original paper and every later student copies a
chosen share of the sentences of an earlier student in the same group, with
some of the copied sentences lightly reworded. The copied share varies from
student to student, so pairwise similarity spans a wide range. Three "bridge"
students mix material from two topics, which links the groups at low thresholds.

Everything is deterministic for a given seed. Only the standard library is used.
"""

import random
import re
from dataclasses import dataclass, field

MAX_COPY = 0.45  # largest share of a parent's sentences a student copies
MAX_MIX = 0.9  # largest share of vocabulary borrowed from the neighbouring topic

SECTIONS = ("Abstract", "Introduction", "Related Work", "Methodology", "Results", "Discussion", "Conclusion")
SENTENCES_PER_SECTION = {
    "Abstract": 3,
    "Introduction": 4,
    "Related Work": 3,
    "Methodology": 4,
    "Results": 4,
    "Discussion": 3,
    "Conclusion": 2,
}

TEMPLATES: dict[str, list[str]] = {
    "Abstract": [
        "This paper investigates {problem} using {method} and evaluates it on {dataset}.",
        "We present a study of {problem}, focusing on {method} combined with {method2}.",
        "Experiments on {dataset} show a {metric} of {n1} percent and a {metric2} of {n2} percent.",
        "Our results indicate that {finding}.",
        "The proposed approach offers a practical route to {app}.",
        "We also discuss why {limit}.",
        "Overall, the findings suggest that careful design of {term} matters more than model size.",
        "The work contributes a reproducible pipeline for {problem}.",
    ],
    "Introduction": [
        "{Problem} remains an open challenge for {stakeholder}, and interest in the area has grown rapidly in recent years.",
        "Traditional approaches rely on manual effort and struggle to scale as the volume of {term} increases.",
        "Recent advances in {method} have shown promise, yet few studies examine how they behave outside controlled benchmarks.",
        "The motivation for this work comes from the need for {app} that is both accurate and affordable.",
        "We therefore ask whether {method2} can improve {metric} without increasing the cost of {term2}.",
        "The remainder of this paper describes related work, our methodology, the results and a discussion of limitations.",
        "Understanding {term} is essential because errors in this area have direct consequences for {stakeholder}.",
        "This study is motivated by the gap between laboratory results and real deployment of {app}.",
    ],
    "Related Work": [
        "Earlier studies of {problem} mostly used hand-crafted features and reported modest {metric}.",
        "Work on {method} by several research groups demonstrated clear gains over classical baselines.",
        "A number of authors have used {dataset} as a benchmark, although protocols differ between papers.",
        "Other researchers combined {method2} with {term} to reduce the need for labelled data.",
        "Surveys in this field note that reported {metric2} values are often hard to compare across studies.",
        "Few papers discuss the fact that {limit}, which we treat as a central concern.",
        "Our work builds on this literature but focuses on {app} in realistic conditions.",
        "The closest prior work uses {method}, whereas we additionally examine {term2}.",
    ],
    "Methodology": [
        "We train {method} on {dataset}, using {n3} percent of the data for training and the rest for validation and testing.",
        "Preprocessing includes normalisation of {term} and removal of corrupted or duplicate records.",
        "{Method2} is added to improve robustness, and hyperparameters are tuned with a small grid search.",
        "Performance is measured with {metric} and {metric2}, averaged over {n4} independent runs.",
        "All experiments were run on a single workstation with one GPU, and random seeds were fixed for reproducibility.",
        "We compare against two baselines, a simple linear model and an earlier version of {method}.",
        "To avoid leakage, records from the same source were kept in a single split.",
        "The training procedure uses early stopping and a decaying learning rate.",
    ],
    "Results": [
        "On {dataset} the system reaches a {metric} of {n1} percent and a {metric2} of {n2} percent.",
        "Compared with the baseline, {method} improves {metric} by {n5} percentage points.",
        "Removing {method2} lowers {metric2} noticeably, which confirms its contribution.",
        "We observe that {finding}.",
        "Variance across runs is small, with a standard deviation below {n6} percentage points.",
        "Errors are concentrated in a few difficult cases, which we examine in the discussion.",
        "Training time stays under {n7} hours, so the approach is practical for routine use.",
        "Results on a held-out subset agree with the main experiment within a narrow margin.",
    ],
    "Discussion": [
        "A key limitation is that {limit}.",
        "These results should be read with care because {dataset} may not represent every setting for {stakeholder}.",
        "The finding that {finding} deserves further study.",
        "From a practical view, {app} would require close cooperation with {stakeholder}.",
        "Ethical aspects such as fairness and transparency must be addressed before deployment.",
        "We believe the main contribution is a clear account of how {term} influences {metric}.",
    ],
    "Conclusion": [
        "In summary, {method} offers a useful and affordable way to approach {problem}.",
        "Future work will explore {future} and test the approach on larger and more varied data.",
        "We hope this study encourages more careful evaluation of {app}.",
        "The code and settings will be shared to help others reproduce the experiments.",
    ],
}

TOPICS: list[dict] = [
    {
        "name": "Deep learning for chest X-ray diagnosis",
        "problems": [
            "early detection of pneumonia",
            "automated screening for tuberculosis",
            "triage of abnormal chest radiographs",
            "detection of lung nodules",
            "reducing radiologist workload in emergency departments",
        ],
        "methods": [
            "a convolutional neural network",
            "transfer learning from ImageNet",
            "a ResNet-50 backbone",
            "a DenseNet-121 classifier",
            "an attention-based vision transformer",
            "heavy data augmentation",
            "a U-Net segmentation stage",
            "ensemble averaging of several networks",
        ],
        "datasets": [
            "the NIH ChestX-ray14 collection",
            "the CheXpert dataset",
            "the MIMIC-CXR archive",
            "the Shenzhen tuberculosis set",
            "a hospital dataset of twelve thousand radiographs",
        ],
        "metrics": ["sensitivity", "specificity", "area under the ROC curve", "F1 score", "precision at fixed recall"],
        "findings": [
            "pretraining on natural images speeds up convergence",
            "class imbalance lowers recall for rare conditions",
            "image resolution matters less than expected above 512 pixels",
            "heat maps highlight clinically plausible regions",
            "label noise in automatically mined reports limits accuracy",
            "models trained at one hospital lose accuracy at another",
        ],
        "limits": [
            "labels extracted from reports are noisy",
            "all images came from a small number of scanners",
            "rare findings are under-represented in the training data",
            "radiologists were not involved in every annotation",
        ],
        "futures": [
            "multi-hospital validation",
            "uncertainty estimates for each prediction",
            "joint use of images and clinical notes",
            "prospective trials in an emergency department",
        ],
        "apps": [
            "decision support for radiologists",
            "rapid screening in rural clinics",
            "automatic prioritisation of urgent scans",
            "second-reader systems in busy hospitals",
        ],
        "stakeholders": ["radiologists", "hospital administrators", "patients in under-served regions"],
        "terms": [
            "radiographs",
            "image resolution",
            "diagnostic labels",
            "scanner differences",
            "annotation quality",
            "clinical reports",
        ],
    },
    {
        "name": "Federated learning for privacy-preserving healthcare",
        "problems": [
            "training diagnostic models without sharing patient records",
            "privacy-preserving analysis of hospital data",
            "collaborative learning across hospitals",
            "protecting patient identity in shared models",
            "learning from fragmented electronic health records",
        ],
        "methods": [
            "federated averaging",
            "differential privacy with gradient clipping",
            "secure aggregation of model updates",
            "personalised federated models",
            "homomorphic encryption of updates",
            "client selection by data quality",
            "knowledge distillation between sites",
            "adaptive local training rounds",
        ],
        "datasets": [
            "a simulated network of ten hospitals",
            "the eICU collaborative database",
            "partitioned MIMIC-III records",
            "a synthetic cohort of diabetic patients",
            "a federated split of the CheXpert images",
        ],
        "metrics": [
            "global accuracy",
            "communication cost per round",
            "privacy budget epsilon",
            "convergence speed",
            "worst-site accuracy",
        ],
        "findings": [
            "non-identical data across sites slows convergence",
            "tight privacy budgets reduce accuracy by a few points",
            "secure aggregation adds little overhead on modern networks",
            "personalisation helps small hospitals the most",
            "communication rather than computation is the main bottleneck",
            "attackers can recover features from unprotected gradients",
        ],
        "limits": [
            "the simulated sites are more uniform than real hospitals",
            "privacy guarantees assume honest-but-curious participants",
            "network failures were not modelled",
            "only a small number of sites took part",
        ],
        "futures": [
            "asynchronous update schemes",
            "formal audits of the privacy guarantees",
            "cross-border regulatory analysis",
            "deployment in a real hospital consortium",
        ],
        "apps": [
            "joint model training between competing hospitals",
            "privacy-compliant research collaborations",
            "shared prediction of patient readmission",
            "regulation-friendly medical analytics",
        ],
        "stakeholders": ["hospital data officers", "patients", "regulators"],
        "terms": [
            "patient records",
            "model updates",
            "privacy budgets",
            "data heterogeneity",
            "communication rounds",
            "gradient leakage",
        ],
    },
    {
        "name": "Forecasting solar and wind power for smart grids",
        "problems": [
            "short-term forecasting of solar generation",
            "wind power prediction for grid balancing",
            "reducing curtailment of renewable energy",
            "day-ahead scheduling under uncertain supply",
            "estimating ramp events in wind farms",
        ],
        "methods": [
            "a long short-term memory network",
            "gradient boosted decision trees",
            "a temporal convolutional network",
            "quantile regression forests",
            "numerical weather features combined with machine learning",
            "a transformer for time series",
            "a physics-informed baseline model",
            "ensemble forecasts with bias correction",
        ],
        "datasets": [
            "the NREL solar integration data",
            "ten years of turbine records from a coastal wind farm",
            "satellite irradiance data over a desert region",
            "the Global Energy Forecasting Competition data",
            "a regional grid dataset with hourly load",
        ],
        "metrics": [
            "mean absolute error",
            "root mean square error",
            "skill score against persistence",
            "pinball loss",
            "forecast bias",
        ],
        "findings": [
            "cloud cover is the dominant source of solar error",
            "wind forecasts degrade quickly beyond six hours",
            "adding weather features cuts error more than deeper networks",
            "probabilistic forecasts are more useful to operators than point estimates",
            "seasonal effects require separate calibration",
            "ensembles reduce the worst-case error",
        ],
        "limits": [
            "only one geographic region was studied",
            "sensor outages created gaps in the history",
            "extreme weather events are rare in the data",
            "no live grid operator was involved",
        ],
        "futures": [
            "intra-hour forecasting with sky cameras",
            "joint forecasts of load and generation",
            "integration with battery dispatch",
            "forecasts under climate change scenarios",
        ],
        "apps": [
            "grid operators scheduling reserves",
            "energy traders bidding in day-ahead markets",
            "microgrids with high solar share",
            "demand response programmes",
        ],
        "stakeholders": ["grid operators", "energy traders", "utility customers"],
        "terms": [
            "irradiance",
            "turbine output",
            "weather forecasts",
            "load profiles",
            "ramp events",
            "forecast horizons",
        ],
    },
    {
        "name": "Electric vehicle charging and battery management",
        "problems": [
            "scheduling electric vehicle charging to avoid grid peaks",
            "estimating battery state of health",
            "placement of public fast-charging stations",
            "extending battery life under fast charging",
            "predicting charging demand in cities",
        ],
        "methods": [
            "reinforcement learning for charging control",
            "an extended Kalman filter",
            "mixed integer optimisation",
            "a data-driven degradation model",
            "a digital twin of the battery pack",
            "clustering of charging sessions",
            "model predictive control",
            "a gradient boosting regressor",
        ],
        "datasets": [
            "charging records from a municipal network",
            "the NASA battery ageing dataset",
            "trip data from a taxi fleet",
            "a simulated district with two thousand vehicles",
            "telemetry from a delivery vehicle fleet",
        ],
        "metrics": [
            "peak load reduction",
            "capacity estimation error",
            "average waiting time",
            "cost per charged kilowatt hour",
            "cycle life gain",
        ],
        "findings": [
            "smart scheduling flattens evening peaks without inconveniencing drivers",
            "fast charging above a threshold accelerates capacity fade",
            "temperature is the strongest predictor of degradation",
            "drivers accept delayed charging when given clear price signals",
            "station placement based on trip data beats population-based placement",
            "state-of-charge estimates drift without periodic recalibration",
        ],
        "limits": [
            "driver behaviour was simulated rather than observed",
            "battery chemistry differs between vehicle models",
            "the data covers only mild climates",
            "grid constraints were simplified",
        ],
        "futures": [
            "vehicle-to-grid services",
            "second-life use of retired batteries",
            "bidirectional charging pilots",
            "coordination with rooftop solar",
        ],
        "apps": [
            "municipal charging networks",
            "fleet depots with limited grid capacity",
            "battery warranty assessment",
            "workplace charging programmes",
        ],
        "stakeholders": ["fleet operators", "city planners", "drivers"],
        "terms": [
            "charging sessions",
            "battery temperature",
            "state of charge",
            "grid capacity",
            "trip patterns",
            "degradation curves",
        ],
    },
    {
        "name": "Blockchain for supply chain transparency",
        "problems": [
            "tracing food products from farm to shelf",
            "preventing counterfeit pharmaceuticals",
            "verifying ethical sourcing of raw materials",
            "automating payments between suppliers",
            "reducing disputes over shipment records",
        ],
        "methods": [
            "a permissioned blockchain ledger",
            "smart contracts for milestone payments",
            "zero-knowledge proofs for sensitive data",
            "IoT sensors writing to the ledger",
            "hash anchoring of off-chain documents",
            "a consensus protocol tuned for low latency",
            "role-based access control on shared records",
            "oracle services for external data",
        ],
        "datasets": [
            "a pilot with twelve coffee cooperatives",
            "shipment logs from a pharmaceutical distributor",
            "a simulated network of fifty suppliers",
            "records from a seafood export chain",
            "container tracking data from a port",
        ],
        "metrics": [
            "transaction throughput",
            "confirmation latency",
            "storage cost per record",
            "audit time",
            "dispute resolution time",
        ],
        "findings": [
            "traceability queries finish in seconds instead of days",
            "throughput limits matter little for batch-level records",
            "participants resist sharing commercially sensitive prices",
            "sensor errors, not the ledger, are the weakest link",
            "smart contracts shorten payment cycles for small suppliers",
            "governance rules prove harder than the technology",
        ],
        "limits": [
            "the pilot involved only cooperative members",
            "energy use was not measured",
            "legal recognition of ledger records varies by country",
            "off-chain data can still be falsified",
        ],
        "futures": [
            "interoperability between ledgers",
            "privacy-preserving analytics on shared data",
            "carbon accounting on the ledger",
            "integration with customs systems",
        ],
        "apps": [
            "food safety recalls",
            "pharmaceutical authentication",
            "responsible sourcing audits",
            "cross-border trade documentation",
        ],
        "stakeholders": ["small suppliers", "regulators", "consumers"],
        "terms": [
            "shipment records",
            "supplier identities",
            "provenance data",
            "smart contracts",
            "audit trails",
            "sensor readings",
        ],
    },
]

SYNONYMS = {
    "improves": "raises",
    "approach": "method",
    "significant": "notable",
    "shows": "demonstrates",
    "show": "demonstrate",
    "study": "investigation",
    "results": "findings",
    "reduce": "lower",
    "increase": "raise",
    "clear": "evident",
    "useful": "valuable",
    "small": "modest",
    "large": "sizeable",
    "important": "essential",
    "practical": "workable",
    "however": "nevertheless",
    "because": "since",
    "several": "numerous",
    "main": "principal",
    "offers": "provides",
    "challenge": "difficulty",
    "recent": "latest",
    "need": "requirement",
    "examine": "analyse",
    "confirms": "verifies",
    "noticeably": "markedly",
    "carefully": "thoroughly",
    "affordable": "inexpensive",
    "rapidly": "quickly",
    "mostly": "largely",
    "difficult": "hard",
    "narrow": "tight",
    "routine": "everyday",
    "close": "tight",
}

# Topics that share some vocabulary: health, health, energy, energy, supply chain.
NEIGHBOUR = {0: 1, 1: 0, 2: 3, 3: 2, 4: 3}

REF_AUTHORS = [
    "Chen",
    "Okafor",
    "Mehta",
    "Silva",
    "Kowalski",
    "Nakamura",
    "Haddad",
    "Lindqvist",
    "Rao",
    "Moreau",
    "Duarte",
    "Ivanova",
]
REF_FORMS = [
    "{a} and {b} ({y}). {t}. Journal of Applied Data Science, {v}({i}).",
    "{a} et al. ({y}). {t}. Proceedings of the International Conference on Applied Research, pp. {p}.",
    "{a} and {b} ({y}). {t}. IEEE Transactions on Emerging Topics, {v}({i}).",
]


@dataclass
class Paper:
    """One generated student paper."""

    index: int
    topic: int
    parent: int | None
    copy_fraction: float
    title: str
    sentences: dict[str, list[str]] = field(default_factory=dict)
    references: list[str] = field(default_factory=list)

    def text(self) -> str:
        """Render the paper as plain text with section headings."""
        parts = [self.title, ""]
        for section in SECTIONS:
            parts += [section, " ".join(self.sentences[section]), ""]
        parts += ["References", *self.references]
        return "\n".join(parts).strip() + "\n"

    def flat(self) -> list[tuple[str, int]]:
        """Return ``(section, position)`` for every sentence, in reading order."""
        return [(s, i) for s in SECTIONS for i in range(len(self.sentences[s]))]


def _fill(template: str, slots: dict[str, str]) -> str:
    """Fill ``{slot}`` and ``{Slot}`` (capitalised) placeholders."""

    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        value = slots[key.lower()]
        return value[0].upper() + value[1:] if key[0].isupper() else value

    return re.sub(r"\{(\w+)\}", repl, template)


def _slots(topic: dict, rng: random.Random, other: dict | None = None, mix: float = 0.0) -> dict[str, str]:
    """Choose the vocabulary and numbers that characterise one student's paper.

    Args:
        topic: The student's main topic.
        rng: Random source.
        other: A neighbouring topic whose vocabulary is blended in.
        mix: Probability that any one slot is filled from ``other`` instead.
    """

    def pool(key: str) -> list[str]:
        return other[key] if other is not None and rng.random() < mix else topic[key]

    def pick(key: str) -> str:
        return rng.choice(pool(key))

    def pick2(key: str) -> tuple[str, str]:
        first = rng.choice(pool(key))
        second = rng.choice([x for x in pool(key) if x != first] or [first])
        return first, second

    m1, m2 = pick2("methods")
    k1, k2 = pick2("metrics")
    t1, t2 = pick2("terms")
    return {
        "problem": pick("problems"),
        "method": m1,
        "method2": m2,
        "dataset": pick("datasets"),
        "metric": k1,
        "metric2": k2,
        "finding": pick("findings"),
        "limit": pick("limits"),
        "future": pick("futures"),
        "app": pick("apps"),
        "stakeholder": pick("stakeholders"),
        "term": t1,
        "term2": t2,
        "n1": str(rng.randint(78, 96)),
        "n2": str(rng.randint(74, 95)),
        "n3": str(rng.choice([60, 70, 75, 80])),
        "n4": str(rng.choice([3, 5, 10])),
        "n5": f"{rng.uniform(1.5, 9):.1f}",
        "n6": f"{rng.uniform(0.4, 2.5):.1f}",
        "n7": str(rng.choice([2, 4, 6, 12])),
    }


def _reword(sentence: str, rng: random.Random, strength: float) -> str:
    """Swap a share of words for synonyms, mimicking light paraphrasing."""

    def repl(match: re.Match[str]) -> str:
        word = match.group(0)
        swap = SYNONYMS.get(word.lower())
        if swap and rng.random() < strength:
            return swap.capitalize() if word[0].isupper() else swap
        return word

    return re.sub(r"[A-Za-z]+", repl, sentence)


def _fresh_paper(index: int, topic_id: int, rng: random.Random, mix: float = 0.0) -> Paper:
    """Write an original paper for a topic, blending in a neighbouring topic's vocabulary by ``mix``."""
    topic = TOPICS[topic_id]
    slots = _slots(topic, rng, TOPICS[NEIGHBOUR[topic_id]], mix)
    sentences: dict[str, list[str]] = {}
    for section in SECTIONS:
        chosen = rng.sample(TEMPLATES[section], SENTENCES_PER_SECTION[section])
        sentences[section] = [_fill(t, slots) for t in chosen]
    title = f"{slots['method'].capitalize()} for {slots['problem']}"
    refs = []
    for _ in range(3):
        a, b = rng.sample(REF_AUTHORS, 2)
        refs.append(
            rng.choice(REF_FORMS).format(
                a=a,
                b=b,
                y=rng.randint(2016, 2025),
                t=rng.choice(topic["findings"]).capitalize(),
                v=rng.randint(4, 40),
                i=rng.randint(1, 4),
                p=f"{rng.randint(10, 400)}-{rng.randint(401, 460)}",
            )
        )
    return Paper(index, topic_id, None, 0.0, title, sentences, refs)


def _derive(index: int, parent: Paper, fraction: float, reword: float, mix: float, rng: random.Random) -> Paper:
    """Write a paper that copies ``fraction`` of ``parent``'s sentences, rewording some of them."""
    own = _fresh_paper(index, parent.topic, rng, mix)
    slots = list(own.flat())
    count = round(fraction * len(slots))
    for section, position in rng.sample(slots, count):
        copied = parent.sentences[section][position]
        own.sentences[section][position] = _reword(copied, rng, 0.9) if rng.random() < reword else copied
    own.parent, own.copy_fraction = parent.index, fraction
    own.title = parent.title if fraction >= 0.5 and rng.random() < 0.5 else own.title
    return own


def generate_class(seed: int = 7, students: int = 50, topics: int = 5) -> list[Paper]:
    """Generate the whole class.

    Students are assigned to topics in contiguous blocks. The first student of a
    block is the original author. Each later student copies a share of the
    sentences of an earlier student in the block; the share grows with position
    in the block, but is shuffled so it is not monotone.

    Args:
        seed: Random seed.
        students: Number of students.
        topics: Number of topics used (at most ``len(TOPICS)``).

    Returns:
        Papers in submission order (earlier authors first within each topic).
    """
    rng = random.Random(seed)
    per_topic = students // topics
    papers: list[Paper] = []
    for topic_id in range(topics):
        block: list[Paper] = []
        shares = [0.0] + sorted(rng.uniform(0.03, MAX_COPY) for _ in range(per_topic - 1))
        rest = shares[1:]
        rng.shuffle(rest)
        shares = [0.0, *rest]
        for position in range(per_topic):
            index = len(papers) + 1
            mix = rng.random() ** 1.2 * MAX_MIX
            if position == 0:
                paper = _fresh_paper(index, topic_id, rng, mix)
            else:
                parent = block[0] if rng.random() < 0.5 else rng.choice(block)
                paper = _derive(index, parent, shares[position], rng.uniform(0.2, 0.8), mix, rng)
            block.append(paper)
            papers.append(paper)
    return papers
