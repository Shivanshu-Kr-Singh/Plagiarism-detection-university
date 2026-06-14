import re

def get_word_shingles(text, k=3):
    """Best for Text/Essays. Groups words together."""
    words = re.findall(r'\w+', text.lower())
    if len(words) < k:
        return [" ".join(words)]
    return [" ".join(words[i:i + k]) for i in range(len(words) - k + 1)]

def get_char_k_grams(text, k=15):
    """Best for Code. Groups characters together, ignoring whitespace."""
    content = "".join(text.split()) # Strip whitespace for code robustness
    if len(content) < k:
        return [content]
    return [content[i:i + k] for i in range(len(content) - k + 1)]