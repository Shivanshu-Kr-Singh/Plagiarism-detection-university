import os
import re
import sys

# Ensure core modules are importable
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir  = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)


def extract_text(file_path: str) -> str:
    """
    Extract human-readable text from any supported file type.
    Uses the same extraction logic as the ML engine so the report
    shows actual content, not raw binary/markup.
    """
    try:
        from core.extraction import extract_file
        result = extract_file(file_path)
        return result.get('content', '') or ''
    except Exception:
        pass

    # Fallback: try reading as plain text
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()
    except Exception as e:
        return f"[Could not read file: {e}]"


class PlagiarismVisualizer:
    def __init__(self):
        self.ignore_words = {
            "and", "the", "is", "in", "it", "of", "for", "with", "as", "at",
            "to", "on", "by", "an", "a", "be", "this", "that", "was", "are",
            "or", "so", "if", "not", "but", "from", "have", "has", "had",
            "do", "does", "did", "will", "would", "could", "should",
        }

        self.html_template = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Plagiarism Report — {file1_name} vs {file2_name}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Segoe UI', system-ui, sans-serif;
      background: #f0f2f5;
      color: #1a1a2e;
      padding: 24px;
    }}
    .header {{
      background: white;
      border-radius: 12px;
      padding: 24px 28px;
      margin-bottom: 20px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    }}
    .header h1 {{
      font-size: 1.3rem;
      font-weight: 700;
      color: #1a1a2e;
      margin-bottom: 16px;
    }}
    .stats {{
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
    }}
    .stat {{
      flex: 1;
      min-width: 140px;
      background: #f8f9fa;
      border-radius: 10px;
      padding: 16px;
      text-align: center;
      border: 1px solid #e9ecef;
    }}
    .stat-label {{
      font-size: 0.75rem;
      color: #6c757d;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 6px;
    }}
    .stat-value {{
      font-size: 1.8rem;
      font-weight: 800;
      color: #e74c3c;
    }}
    .stat-value.ok {{ color: #27ae60; }}
    .note {{
      margin-top: 14px;
      padding: 10px 14px;
      background: #e8f4fd;
      border-left: 4px solid #3498db;
      border-radius: 4px;
      font-size: 0.82rem;
      color: #2471a3;
    }}
    .panes {{
      display: flex;
      gap: 16px;
    }}
    .pane {{
      flex: 1;
      background: white;
      border-radius: 12px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.08);
      overflow: hidden;
      display: flex;
      flex-direction: column;
      max-height: 72vh;
    }}
    .pane-header {{
      padding: 12px 18px;
      font-weight: 600;
      font-size: 0.85rem;
      border-bottom: 1px solid #e9ecef;
    }}
    .pane-header.left  {{ background: #fff5f5; color: #c0392b; }}
    .pane-header.right {{ background: #fffbf0; color: #d68910; }}
    .pane-body {{
      padding: 18px;
      overflow-y: auto;
      flex: 1;
      font-size: 0.9rem;
      line-height: 1.9;
      white-space: pre-wrap;
      word-break: break-word;
    }}
    .match {{
      background: #ffdce0;
      color: #c0392b;
      border-radius: 3px;
      padding: 1px 2px;
      font-weight: 600;
    }}
  </style>
</head>
<body>
  <div class="header">
    <h1>Plagiarism Analysis Report</h1>
    <div class="stats">
      <div class="stat">
        <div class="stat-label">Overall Similarity</div>
        <div class="stat-value">{overall}</div>
      </div>
      <div class="stat">
        <div class="stat-label">AI Semantic Match</div>
        <div class="stat-value">{semantic}</div>
      </div>
      <div class="stat">
        <div class="stat-label">Fingerprint Match</div>
        <div class="stat-value">{fingerprint}</div>
      </div>
    </div>
    <div class="note">
      <b>Highlighted words</b> appear in both submissions and are considered significant matching tokens.
    </div>
  </div>

  <div class="panes">
    <div class="pane">
      <div class="pane-header left">📄 {file1_name}</div>
      <div class="pane-body">{content1}</div>
    </div>
    <div class="pane">
      <div class="pane-header right">📄 {file2_name}</div>
      <div class="pane-body">{content2}</div>
    </div>
  </div>
</body>
</html>"""

    def _get_important_tokens(self, text: str) -> set:
        tokens = re.findall(r'\b\w+\b', text.lower())
        return set(t for t in tokens if t not in self.ignore_words and len(t) > 3)

    def _apply_highlights(self, text: str, match_tokens: set) -> str:
        parts = re.split(r'(\b\w+\b)', text)
        out = []
        for part in parts:
            if part.lower().strip() in match_tokens:
                out.append(f'<span class="match">{part}</span>')
            else:
                # Escape HTML special chars in non-highlighted parts
                safe = part.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                out.append(safe)
        return ''.join(out)

    def generate_report(self, file1_path: str, file2_path: str, results: dict,
                        output_path: str = "data/reports/report.html"):
        # Extract human-readable text (handles PDF, DOCX, .py, .java, .txt etc.)
        text1 = extract_text(file1_path)
        text2 = extract_text(file2_path)

        # Find shared important tokens for highlighting
        tokens1 = self._get_important_tokens(text1)
        tokens2 = self._get_important_tokens(text2)
        match_tokens = tokens1 & tokens2

        content1 = self._apply_highlights(text1, match_tokens)
        content2 = self._apply_highlights(text2, match_tokens)

        overall = results.get('overall_similarity', '0%')
        semantic = results.get('semantic_match', 'N/A')
        fingerprint = results.get('fingerprint_match', 'N/A')

        html = self.html_template.format(
            overall=overall,
            semantic=semantic,
            fingerprint=fingerprint,
            file1_name=os.path.basename(file1_path),
            file2_name=os.path.basename(file2_path),
            content1=content1,
            content2=content2,
        )

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
