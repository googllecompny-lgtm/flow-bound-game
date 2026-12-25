"""The CSV reader must split text the way Unreal's own parser does."""

import pytest

from movenumbers import csvtext


def cells(text):
    return [row.cells for row in csvtext.parse_rows(text)]


def test_plain_rows_and_line_numbers():
    rows = csvtext.parse_rows("---,A,B\nOne,1,2\nTwo,3,4\n")
    assert [row.cells for row in rows] == [("---", "A", "B"), ("One", "1", "2"), ("Two", "3", "4")]
    assert [row.line for row in rows] == [1, 2, 3]


def test_windows_and_old_mac_line_endings():
    assert cells("a,b\r\nc,d\r\n") == [("a", "b"), ("c", "d")]
    assert cells("a,b\rc,d") == [("a", "b"), ("c", "d")]


def test_empty_line_gives_no_row_but_keeps_the_count():
    rows = csvtext.parse_rows("a,b\n\n\nc,d\n")
    assert [row.cells for row in rows] == [("a", "b"), ("c", "d")]
    assert [row.line for row in rows] == [1, 4]


def test_line_of_spaces_is_a_row_with_one_cell():
    assert cells("a,b\n   \n") == [("a", "b"), ("   ",)]


def test_comma_at_the_very_end_adds_an_empty_cell():
    assert cells("a,b,") == [("a", "b", "")]
    assert cells("a,b,\n") == [("a", "b", "")]


def test_quoted_cell_keeps_commas_line_breaks_and_doubled_quotes():
    rows = csvtext.parse_rows('Name,"0,13","two\nlines","say ""hi"""\nNext,1\n')
    assert rows[0].cells == ("Name", "0,13", "two\nlines", 'say "hi"')
    assert rows[0].quoted == (False, True, True, True)
    assert rows[1].cells == ("Next", "1")
    assert rows[1].line == 3  # the quoted line break was counted


def test_quote_in_the_middle_of_a_cell_is_ordinary_text():
    assert cells('a,5" wide,c\n') == [("a", '5" wide', "c")]


def test_cells_are_not_trimmed():
    assert cells("a, 0.13 ,b\n") == [("a", " 0.13 ", "b")]


def test_empty_text_has_no_rows():
    assert csvtext.parse_rows("") == []


def test_names_are_cleaned_the_way_unreal_cleans_them():
    assert csvtext.clean_name(" Light Shot\t") == "LightShot"
    assert csvtext.clean_name("\"Heavy,'Shot'\"") == "HeavyShot"
    assert csvtext.same_name("lightshot", "LightShot")
    assert csvtext.is_none_name("") and csvtext.is_none_name("NONE") and not csvtext.is_none_name("Dash")


def test_decode_accepts_byte_order_marks():
    assert csvtext.decode(b"\xef\xbb\xbfa,b")[0] == "a,b"
    assert csvtext.decode("a,b".encode("utf-16"))[0] == "a,b"
    assert csvtext.decode("a,b".encode("utf-8")) == ("a,b", "UTF-8")


def test_decode_refuses_text_that_is_not_utf8():
    with pytest.raises(csvtext.CsvReadError):
        csvtext.decode(b"Name,Caf\xe9\n")
