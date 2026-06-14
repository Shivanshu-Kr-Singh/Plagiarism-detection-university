from sentence_transformers import SentenceTransformer, util

class SemanticComparator:
    def __init__(self, model_name='all-MiniLM-L6-v2'):
        # Lightweight and fast for university-sized batches
        self.model = SentenceTransformer(model_name)

    def calculate_semantic_similarity(self, text1, text2):
        """
        Uses Cosine Similarity on SBERT embeddings to find meaning-based overlap.
        """
        if not text1.strip() or not text2.strip():
            return 0.0

        # Create vectors
        emb1 = self.model.encode(text1, convert_to_tensor=True)
        emb2 = self.model.encode(text2, convert_to_tensor=True)

        # Compute cosine similarity
        cosine_score = util.cos_sim(emb1, emb2)
        
        return float(cosine_score[0][0])

if __name__ == "__main__":
    # Test Block
    sem = SemanticComparator()
    t1 = "The database reduces redundancy."
    t2 = "Information systems minimize duplicate data."
    print(f"Semantic Score: {sem.calculate_semantic_similarity(t1, t2) * 100:.2f}%")