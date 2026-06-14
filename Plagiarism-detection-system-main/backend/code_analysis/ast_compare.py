import ast

class ASTComparator:
    def __init__(self):
        pass

    def _get_node_list(self, node):
        """
        Walks through the AST and returns a list of node types.
        Example: ['FunctionDef', 'arguments', 'Return', 'BinOp', 'Add']
        """
        node_list = []
        for n in ast.walk(node):
            node_list.append(type(n).__name__)
        return node_list

    def calculate_ast_similarity(self, code1, code2):
        """
        Parses two Python snippets and compares their logical structures.
        Returns a score between 0.0 and 1.0.
        """
        try:
            # Parse the code into trees
            tree1 = ast.parse(code1)
            tree2 = ast.parse(code2)

            # Convert trees to sequences of logic "nodes"
            nodes1 = self._get_node_list(tree1)
            nodes2 = self._get_node_list(tree2)

            # Compare sequences using Jaccard Similarity
            set1 = set(nodes1)
            set2 = set(nodes2)

            if not set1 or not set2:
                return 0.0

            intersection = len(set1.intersection(set2))
            union = len(set1.union(set2))

            return intersection / union

        except SyntaxError:
            # If it's not valid Python (e.g., C++ or Java), 
            # this basic AST parser will return 0. 
            # In Phase 4, we would add tree-sitter for other languages.
            return 0.0
        except Exception as e:
            print(f"AST Error: {e}")
            return 0.0

if __name__ == "__main__":
    # Test Block
    comp = ASTComparator()
    code_a = "def test(x): return x * 2"
    code_b = "def func(val): return val * 2"
    
    score = comp.calculate_ast_similarity(code_a, code_b)
    print(f"AST Structural Similarity: {score * 100:.2f}%")