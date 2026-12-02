"""Small, varied programs used to centre embeddings.

Embeddings of *any* two programs share a large common component, which makes
their raw cosine similarity uniformly high (0.95+ for CodeBERT and for an
untrained GNN). Subtracting the mean embedding of this reference set removes
that component, so the remaining cosine reflects what is specific to a program.
"""

PYTHON_REFERENCE_PROGRAMS: tuple[str, ...] = (
    "def f(a):\n    t = 0\n    for x in a:\n        t += x\n    return t\n",
    "class C:\n    def __init__(self, p):\n        self.p = p\n    def get(self):\n        return self.p\n",
    "import os\ndef g(path):\n    with open(path) as h:\n        data = h.read()\n    return data.split()\n",
    "def h(n):\n    if n < 2:\n        return n\n    return h(n - 1) + h(n - 2)\n",
    "def k(d):\n    out = {}\n    for key, v in d.items():\n        if v > 0:\n            out[key] = v\n    return out\n",
    "x = 1\ny = 2\nprint(x + y)\n",
    "def w(items):\n    i = 0\n    while i < len(items):\n        items[i] = items[i] * 2\n        i += 1\n    return items\n",
    "try:\n    v = int(input())\nexcept ValueError:\n    v = 0\nprint(v)\n",
)

OTHER_LANGUAGE_REFERENCE_PROGRAMS: tuple[str, ...] = (
    "#include <vector>\nint sum(std::vector<int>& v){int s=0;for(int x:v)s+=x;return s;}",
    "public class A { static int add(int a,int b){ return a+b; } }",
    "function f(a){ return a.map(x => x*2); }",
)

REFERENCE_PROGRAMS: tuple[str, ...] = PYTHON_REFERENCE_PROGRAMS + OTHER_LANGUAGE_REFERENCE_PROGRAMS
