from core.preprocessing import normalize_code, normalize_variables, remove_comments


class TestRemoveComments:
    def test_python_comment(self):
        assert "comment" not in remove_comments("x = 1  # a comment\ny = 2")

    def test_c_line_comment(self):
        assert "gone" not in remove_comments("int a; // gone\nint b;")

    def test_c_block_comment_spanning_lines(self):
        result = remove_comments("int a; /* multi\nline */ int b;")
        assert "multi" not in result
        assert "int b;" in result

    def test_code_is_preserved(self):
        assert remove_comments("x = 1\n") == "x = 1\n"


class TestNormalizeVariables:
    def test_identifiers_become_a_placeholder(self):
        assert normalize_variables("alpha = beta + alpha") == "v = v + v"

    def test_keywords_are_preserved(self):
        assert normalize_variables("def total(items): return None") == "def v(v): return None"

    def test_result_does_not_depend_on_declaration_order(self):
        a = normalize_variables("def f(): pass\ndef g(): return 1")
        b = normalize_variables("def g(): return 1\ndef f(): pass")
        assert sorted(a.split("\n")) == sorted(b.split("\n"))

    def test_numbers_and_operators_untouched(self):
        assert normalize_variables("x = 42 * 3.5") == "v = 42 * 3.5"


class TestNormalizeCode:
    def test_whitespace_collapsed(self):
        assert normalize_code("a   =\n\t1") == "v = 1"

    def test_empty_input(self):
        assert normalize_code("") == ""
        assert normalize_code("   \n  # only a comment") == ""

    def test_same_logic_different_names_and_comments_normalise_identically(self):
        a = "def add(a, b):\n    # sum\n    return a + b\n"
        b = "def plus(x, y):\n    return x + y  # total\n"
        assert normalize_code(a) == normalize_code(b)

    def test_different_logic_stays_different(self):
        assert normalize_code("return a + b") != normalize_code("return a * b")

    def test_c_style_function(self):
        code = "int sum(int a, int b) { /* add */ int result = a + b; return result; }"
        assert normalize_code(code) == "int v(int v, int v) { int v = v + v; return v; }"
