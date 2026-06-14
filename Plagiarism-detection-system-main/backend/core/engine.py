import os
import sys

# Ensure local imports work regardless of where you run the script from
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from extraction import extract_file
from preprocessing import normalize_code
from fingerprinting import get_file_fingerprints, calculate_similarity
from embedding_similarity import SemanticComparator

# Handle AST import from sibling folder
sys.path.append(os.path.join(current_dir, '..'))
try:
    from code_analysis.ast_compare import ASTComparator
except ImportError:
    ASTComparator = None

class PlagiarismEngine:
    def __init__(self):
        self.semantic_comp = SemanticComparator()
        self.ast_comp = ASTComparator() if ASTComparator else None

    def compare_two_files(self, file1_path, file2_path):
        try:
            data1 = extract_file(file1_path)
            data2 = extract_file(file2_path)
            is_code = (data1['type'] == 'code')

            content1 = normalize_code(data1['content']) if is_code else data1['content']
            content2 = normalize_code(data2['content']) if is_code else data2['content']

            # Run deterministic logic engines
            f1 = get_file_fingerprints(content1, is_code=is_code)
            f2 = get_file_fingerprints(content2, is_code=is_code)
            fingerprint_score = calculate_similarity(f1, f2)

            ast_score = 0.0
            if is_code and self.ast_comp and file1_path.lower().endswith('.py'):
                ast_score = self.ast_comp.calculate_ast_similarity(data1['content'], data2['content'])

            raw_semantic_score = self.semantic_comp.calculate_semantic_similarity(content1, content2)

            if is_code:
                # I zero out the AI score if there's no structural or exact match.
                if ast_score < 0.1 and fingerprint_score < 0.1:
                    semantic_score_for_math = 0.0 
                else:
                    # Allow a small AI contribution if suspicious.
                    semantic_score_for_math = raw_semantic_score * 0.2
                
                final_score = (ast_score * 0.5) + (fingerprint_score * 0.5) + (semantic_score_for_math)
            else:
                final_score = (raw_semantic_score * 0.7) + (fingerprint_score * 0.3)

            return {
                "file1": os.path.basename(file1_path),
                "file2": os.path.basename(file2_path),
                "type": data1['type'],
                "overall_similarity": f"{round(final_score * 100, 2)}%",
                "semantic_match": f"{round(raw_semantic_score * 100, 2)}%", # Raw score for your info
                "fingerprint_match": f"{round(fingerprint_score * 100, 2)}%",
                "ast_match": f"{round(ast_score * 100, 2)}%" if is_code else "N/A",
                "verdict": self.get_verdict(final_score)
            }
        except Exception as e:
            return {"error": str(e)}

    def get_verdict(self, score):
        if score > 0.6: return "High - Plagiarism Likely"
        if score > 0.3: return "Medium - Suspicious Paraphrasing"
        return "Low - Original Content"