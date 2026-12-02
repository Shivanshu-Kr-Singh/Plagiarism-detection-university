"""Program Dependence Graphs and a graph neural network over them (optional).

Why a PDG instead of an AST
---------------------------
An AST records *syntax*: how the text was written. A Program Dependence Graph
records *semantics*: which statements control which, and which statement uses
a value produced by which. Two programs that use different variable names,
swap a ``for`` for a ``while`` or reorder independent statements have
different ASTs but nearly the same PDG, because the data flow is unchanged.

Limits of this implementation: it handles Python only, treats a method call
such as ``items.append(x)`` as a use *and* a definition of ``items``, and does
not add loop back-edges. It is a deliberate approximation, not a full
compiler analysis.

Note on training: GNN training requires labelled data. For immediate use the
model runs in embedding-only mode. Its weights are fixed random projections
(a seeded initialisation), the node features are structural (statement type
and variable counts), and cosine similarity of the pooled embeddings serves as
a structural-similarity proxy. It carries no learned knowledge.

Measured behaviour: with plain cosine, an untrained GCN scores *every* pair of
programs 0.95 or higher, because all embeddings share a large common
component. Two fixes are applied: embeddings are centred on the mean embedding
of a few reference programs, and the cosine is rescaled with a baseline
(``GNN_COSINE_BASELINE``). The baseline was tuned on only five hand-made cases,
so it has not been validated on real submissions. Keep ``use_gnn`` off unless
you have measured it on your own data.

Why no PyTorch Geometric: the PDGs of student programs have tens of nodes, so
a dense-adjacency graph convolution in plain PyTorch computes exactly the same
thing without the heavy, version-sensitive PyG dependency.
"""

import ast
import logging
from typing import Any

import networkx as nx
import torch
from torch import nn

from core import config
from core.exceptions import GraphBuildError
from core.reference_code import PYTHON_REFERENCE_PROGRAMS

logger = logging.getLogger(__name__)

STATEMENT_TYPES: tuple[str, ...] = (
    "FunctionDef", "ClassDef", "Assign", "AugAssign", "AnnAssign", "Expr", "Return",
    "If", "For", "While", "With", "Try", "Raise", "Assert", "Import", "Delete", "Other",
)  # fmt: skip
NODE_FEATURE_DIM = len(STATEMENT_TYPES) + 2



def _names(node: ast.AST | None, ctx: type) -> set[str]:
    """Collect the ``Name`` identifiers under ``node`` with a given context."""
    if node is None:
        return set()
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ctx)}


class PDGBuilder:
    """Build a program dependence graph from Python source."""

    def build_pdg(self, source_code: str) -> nx.DiGraph:
        """Parse source code into a PDG.

        Nodes are statements with attributes ``node_type``, ``line_number``,
        ``variables_defined`` and ``variables_used``. Edges carry
        ``control=True`` (a statement and the statements it guards) and/or
        ``data=True`` (a definition and a later use of the same variable). A
        pair of statements can have both, so they are flags, not one label;
        ``kind`` names the primary one (``"control"`` wins).

        Args:
            source_code: Python source.

        Returns:
            The directed graph. It has no nodes for an empty program.

        Raises:
            GraphBuildError: If the source is not valid Python.
        """
        try:
            tree = ast.parse(source_code)
        except (SyntaxError, ValueError) as exc:
            raise GraphBuildError(f"Cannot build PDG: {exc}") from exc

        graph = nx.DiGraph()
        self._counter = 0
        self._process_block(tree.body, graph, parent=None, definitions={})
        return graph

    def _process_block(
        self,
        statements: list[ast.stmt],
        graph: nx.DiGraph,
        parent: int | None,
        definitions: dict[str, set[int]],
    ) -> dict[str, set[int]]:
        """Add a list of statements in order, tracking which definitions reach each use."""
        for statement in statements:
            node_id = self._counter
            self._counter += 1
            defined, used = self._header_variables(statement)
            graph.add_node(
                node_id,
                node_type=type(statement).__name__,
                line_number=getattr(statement, "lineno", 0),
                variables_defined=sorted(defined),
                variables_used=sorted(used),
            )
            if parent is not None:
                self._add_edge(graph, parent, node_id, "control")
            for variable in used:
                for origin in definitions.get(variable, ()):
                    if origin != node_id:
                        self._add_edge(graph, origin, node_id, "data")

            inner_definitions = {k: set(v) for k, v in definitions.items()}
            for variable in defined:
                inner_definitions[variable] = {node_id}

            if isinstance(statement, ast.If):
                body_defs = self._process_block(statement.body, graph, node_id, inner_definitions)
                else_defs = self._process_block(statement.orelse, graph, node_id, inner_definitions)
                definitions = self._merge(body_defs, else_defs)
            elif isinstance(statement, ast.For | ast.While | ast.AsyncFor):
                body_defs = self._process_block(statement.body, graph, node_id, inner_definitions)
                else_defs = self._process_block(statement.orelse, graph, node_id, inner_definitions)
                definitions = self._merge(self._merge(body_defs, else_defs), inner_definitions)
            elif isinstance(statement, ast.With | ast.AsyncWith):
                definitions = self._process_block(statement.body, graph, node_id, inner_definitions)
            elif isinstance(statement, ast.Try):
                merged = self._process_block(statement.body, graph, node_id, inner_definitions)
                for handler in statement.handlers:
                    handler_defs = {k: set(v) for k, v in inner_definitions.items()}
                    if handler.name:
                        handler_defs[handler.name] = {node_id}
                    merged = self._merge(merged, self._process_block(handler.body, graph, node_id, handler_defs))
                merged = self._merge(merged, self._process_block(statement.orelse, graph, node_id, inner_definitions))
                definitions = self._process_block(statement.finalbody, graph, node_id, merged)
            elif isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                # A body is its own scope: names defined inside do not leak out.
                self._process_block(statement.body, graph, node_id, inner_definitions)
                definitions = inner_definitions
            else:
                definitions = inner_definitions
        return definitions

    @staticmethod
    def _add_edge(graph: nx.DiGraph, source: int, target: int, flag: str) -> None:
        """Add an edge, or add ``flag`` ("control" or "data") to an existing one."""
        if graph.has_edge(source, target):
            graph[source][target][flag] = True
        else:
            graph.add_edge(source, target, control=False, data=False, kind=flag)
            graph[source][target][flag] = True
        if graph[source][target]["control"]:
            graph[source][target]["kind"] = "control"

    @staticmethod
    def _merge(a: dict[str, set[int]], b: dict[str, set[int]]) -> dict[str, set[int]]:
        """Union of two definition maps (control-flow join)."""
        merged = {k: set(v) for k, v in a.items()}
        for key, value in b.items():
            merged.setdefault(key, set()).update(value)
        return merged

    @staticmethod
    def _header_variables(statement: ast.stmt) -> tuple[set[str], set[str]]:
        """Variables a statement defines and uses, excluding nested statement bodies."""
        defined: set[str] = set()
        used: set[str] = set()
        if isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef):
            defined.add(statement.name)
            defined.update(a.arg for a in ast.walk(statement.args) if isinstance(a, ast.arg))
            for default in [*statement.args.defaults, *statement.args.kw_defaults, *statement.decorator_list]:
                used |= _names(default, ast.Load)
        elif isinstance(statement, ast.ClassDef):
            defined.add(statement.name)
            for base in statement.bases:
                used |= _names(base, ast.Load)
        elif isinstance(statement, ast.If | ast.While):
            used |= _names(statement.test, ast.Load)
        elif isinstance(statement, ast.For | ast.AsyncFor):
            defined |= _names(statement.target, ast.Store)
            used |= _names(statement.iter, ast.Load)
        elif isinstance(statement, ast.With | ast.AsyncWith):
            for item in statement.items:
                used |= _names(item.context_expr, ast.Load)
                defined |= _names(item.optional_vars, ast.Store)
        elif isinstance(statement, ast.Try):
            pass
        else:
            defined |= _names(statement, ast.Store)
            used |= _names(statement, ast.Load)
            if isinstance(statement, ast.AugAssign):
                used |= _names(statement.target, ast.Store)
            if isinstance(statement, ast.Import | ast.ImportFrom):
                defined |= {(a.asname or a.name).split(".")[0] for a in statement.names}
            for call in (n for n in ast.walk(statement) if isinstance(n, ast.Call)):
                if isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
                    defined.add(call.func.value.id)  # items.append(x) mutates items
            for target in (n for n in ast.walk(statement) if isinstance(n, ast.Subscript | ast.Attribute)):
                if isinstance(getattr(target, "ctx", None), ast.Store):
                    defined |= _names(target.value, ast.Load)  # a[i] = x mutates a
        return defined, used


class _GCN(nn.Module):
    """Two dense graph-convolution layers followed by mean pooling."""

    def __init__(self, node_feature_dim: int, hidden_dim: int) -> None:
        """Create the layers.

        Args:
            node_feature_dim: Input feature size per node.
            hidden_dim: Hidden and output size.
        """
        super().__init__()
        self.layer1 = nn.Linear(node_feature_dim, hidden_dim)
        self.layer2 = nn.Linear(hidden_dim, hidden_dim)

    def forward(self, features: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        """Return one embedding for the whole graph (mean over nodes)."""
        hidden = torch.tanh(adjacency @ self.layer1(features))
        hidden = adjacency @ self.layer2(hidden)
        return hidden.mean(dim=0)


class GNNSimilarityModel:
    """Embed program dependence graphs with a graph convolutional network."""

    def __init__(
        self,
        node_feature_dim: int = NODE_FEATURE_DIM,
        hidden_dim: int = config.GNN_HIDDEN_DIM,
        seed: int = 0,
    ) -> None:
        """Create the model with seeded random weights.

        Args:
            node_feature_dim: Size of the per-node feature vector.
            hidden_dim: Embedding size.
            seed: Seed for the weights, so scores are reproducible.
        """
        self.node_feature_dim = node_feature_dim
        self.hidden_dim = hidden_dim
        torch.manual_seed(seed)
        self.network = _GCN(node_feature_dim, hidden_dim).eval()
        self.builder = PDGBuilder()
        self._mean: torch.Tensor | None = None

    def _features(self, pdg: nx.DiGraph) -> tuple[torch.Tensor, torch.Tensor]:
        """Build the feature matrix and normalised adjacency of a PDG."""
        nodes = sorted(pdg.nodes)
        index = {node: i for i, node in enumerate(nodes)}
        features = torch.zeros(len(nodes), self.node_feature_dim)
        for node in nodes:
            attrs: dict[str, Any] = pdg.nodes[node]
            kind = attrs["node_type"] if attrs["node_type"] in STATEMENT_TYPES else "Other"
            features[index[node], STATEMENT_TYPES.index(kind)] = 1.0
            features[index[node], len(STATEMENT_TYPES)] = min(len(attrs["variables_defined"]), 5) / 5.0
            features[index[node], len(STATEMENT_TYPES) + 1] = min(len(attrs["variables_used"]), 5) / 5.0
        adjacency = torch.eye(len(nodes))
        for u, v in pdg.edges:
            adjacency[index[u], index[v]] = adjacency[index[v], index[u]] = 1.0
        inv_sqrt = adjacency.sum(dim=1).pow(-0.5)
        return features, inv_sqrt.unsqueeze(1) * adjacency * inv_sqrt.unsqueeze(0)

    def encode_graph(self, pdg: nx.DiGraph) -> torch.Tensor:
        """Embed a PDG.

        The embedding concatenates the pooled output of the two graph
        convolution layers (mean and scaled sum over nodes) with the pooled
        raw node features, so it keeps both learned-style mixing and the plain
        statement-type histogram.

        Args:
            pdg: Graph from :meth:`PDGBuilder.build_pdg`.

        Returns:
            A tensor of shape ``(2 * hidden_dim + 2 * node_feature_dim,)``.

        Raises:
            GraphBuildError: If the graph has no nodes.
        """
        if pdg.number_of_nodes() == 0:
            raise GraphBuildError("Cannot embed an empty program dependence graph")
        features, adjacency = self._features(pdg)
        with torch.no_grad():
            hidden = torch.tanh(adjacency @ self.network.layer1(features))
            output = adjacency @ self.network.layer2(hidden)
        pooled = [output.mean(dim=0), output.sum(dim=0) / 10.0, features.mean(dim=0), features.sum(dim=0) / 10.0]
        return torch.cat(pooled)

    def _centre(self) -> torch.Tensor:
        """Mean embedding of the reference programs (computed once)."""
        if self._mean is None:
            vectors = [self.encode_graph(self.builder.build_pdg(code)) for code in PYTHON_REFERENCE_PROGRAMS]
            self._mean = torch.stack(vectors).mean(dim=0)
        return self._mean

    def similarity(self, code1: str, code2: str) -> float:
        """Structural similarity of two Python programs.

        Args:
            code1: First program.
            code2: Second program.

        Returns:
            Centred cosine similarity rescaled by ``GNN_COSINE_BASELINE`` and
            clipped to ``[0, 1]``. ``0.0`` if either program is not valid
            Python or is empty.
        """
        try:
            first = self.encode_graph(self.builder.build_pdg(code1))
            second = self.encode_graph(self.builder.build_pdg(code2))
        except GraphBuildError as exc:
            logger.debug("GNN similarity skipped: %s", exc)
            return 0.0
        centre = self._centre()
        cosine = float(torch.nn.functional.cosine_similarity(first - centre, second - centre, dim=0))
        baseline = config.GNN_COSINE_BASELINE
        return float(min(1.0, max(0.0, (cosine - baseline) / (1.0 - baseline))))
