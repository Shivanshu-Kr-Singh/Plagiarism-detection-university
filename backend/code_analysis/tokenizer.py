import io
import tokenize


class CodeTokenizer:
    def tokenize_python(self, code):
        """
        Converts Python code into a list of simplified tokens.
        Removes comments and docstrings.
        """
        tokens = []
        try:
            readline = io.StringIO(code).readline
            for tok in tokenize.generate_tokens(readline):
                # We only care about the TYPE of token for structural comparison
                if tok.type in {tokenize.NAME, tokenize.OP, tokenize.NUMBER}:
                    tokens.append(tok.string)
        except Exception:
            return code.split() # Fallback to simple split
        return tokens

    def tokenize_generic(self, code):
        """For Java/C++, we use regex to pull out valid words/operators."""
        import re
        return re.findall(r'\w+|[^\w\s]', code)