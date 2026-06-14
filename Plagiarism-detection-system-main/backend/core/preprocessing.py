import re

def get_keywords():
    """Returns a set of keywords for Python, C++, and Java to protect them from normalization."""
    return {
        "int", "float", "double", "char", "void", "bool", "long", "short",
        "if", "else", "for", "while", "do", "switch", "case", "default",
        "break", "continue", "return", "class", "public", "private", "protected",
        "static", "final", "import", "package", "include", "std", "using", 
        "namespace", "try", "catch", "throw", "def", "self", "None", "True", "False",
        "main", "printf", "cout", "cin", "scanf", "String", "System", "out", "println"
    }

def remove_comments(code):
    """Removes single-line and multi-line comments for Python, C, C++, and Java."""
    # Remove Python/Shell comments
    code = re.sub(r'#.*', '', code)
    # Remove C-style multi-line comments (/* ... */)
    code = re.sub(r'/\*[\s\S]*?\*/', '', code)
    # Remove C-style single-line comments (// ...)
    code = re.sub(r'//.*', '', code)
    return code

def normalize_variables(code):
    """
    Identifies user-defined variables/functions and replaces them with generic 
    tokens (v1, v2...) while preserving language keywords.
    """
    keywords = get_keywords()
    # Find all potential identifiers
    tokens = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', code)
    
    mapping = {}
    var_count = 1
    
    # First pass: Create mapping for non-keywords
    for token in tokens:
        if token not in keywords and not token.isdigit():
            if token not in mapping:
                mapping[token] = f"v{var_count}"
                var_count += 1
    
    # Second pass: Replace tokens in descending order of length to avoid partial matches
    # Sort keys by length (longest first) so 'myVar' is replaced before 'my'
    for key in sorted(mapping.keys(), key=len, reverse=True):
        code = re.sub(r'\b' + key + r'\b', mapping[key], code)
        
    return code

def normalize_code(code):
    """The master function for code cleaning."""
    code = remove_comments(code)
    code = normalize_variables(code)
    # Convert all whitespace (tabs, newlines) to a single space
    code = re.sub(r'\s+', ' ', code)
    return code.strip()

if __name__ == "__main__":
    test_code = """
    # This is a comment
    int sum(int a, int b) {
        /* Multi-line 
           comment */
        int result = a + b;
        return result;
    }
    """
    print("Normalized Code:\n", normalize_code(test_code))