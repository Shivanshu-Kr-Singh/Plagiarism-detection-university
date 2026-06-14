"""
core/similarity_metrics.py
This file acts as a centralized math library for all similarity calculations.
"""

def jaccard_similarity(set1, set2):
    """
    Computes Jaccard similarity (Intersection over Union).
    Used by: Fingerprinting and AST engines.
    """
    if not set1 or not set2:
        return 0.0
        
    intersection = len(set(set1).intersection(set(set2)))
    union = len(set(set1).union(set(set2)))
    
    return intersection / union

def containment_score(set_small, set_large):
    """
    Checks how much of the smaller set is contained in the larger one.
    Useful for catching if a small snippet was pasted into a huge file.
    """
    if not set_small:
        return 0.0
    intersection = len(set(set_small).intersection(set(set_large)))
    return intersection / len(set_small)