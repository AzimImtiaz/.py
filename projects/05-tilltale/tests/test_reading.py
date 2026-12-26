import pytest

from tilltale.errors import InputError
from tilltale.reading import find_columns, read_file


def test_values_stay_text_and_rows_are_numbered_like_a_spreadsheet(write):
    table = read_file(write("2026-01-05,NA,007,1.50", "", "2026-01-06,None,1,2"))
    assert table.loc[2].tolist() == ["2026-01-05", "NA", "007", "1.50"]
    assert table.loc[4, "product"] == "None"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_encodings_that_excel_uses(tmp_path, encoding):
    path = tmp_path / "sales.csv"
    path.write_bytes("date,product,quantity,price\n2026-01-05,Café,1,€2\n".encode(encoding))
    table = read_file(path)
    assert table.columns[0] == "date"
    assert table.loc[2, "product"] == "Café"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "is empty"),
        (b"\x81\x8d\x00", "not a text file"),
        (b"a,b\n1,2\n1,2,3\n", "Expected 2 fields in line 3, saw 3"),
        (b"a,b\n1,2,3\n1,2,3\n", "more values than there are headings"),
        (b'a,b\n"1,2\n', "not a valid CSV"),
    ],
)
def test_unusable_files_are_explained(tmp_path, content, message):
    path = tmp_path / "sales.csv"
    path.write_bytes(content)
    with pytest.raises(InputError, match=message):
        read_file(path)


def test_missing_file_and_folder_are_explained(tmp_path):
    for path in (tmp_path / "nothing.csv", tmp_path):
        with pytest.raises(InputError, match="Cannot read"):
            read_file(path)


def test_known_headings_are_found_in_any_style(write):
    table = read_file(write(heading="Order_ID,ORDER DATE,Item Name,Qty.,Price Each,Shop"))
    assert find_columns(table, {}) == {
        "date": "ORDER DATE",
        "product": "Item Name",
        "quantity": "Qty.",
        "price": "Price Each",
        "order": "Order_ID",
    }


def test_chosen_heading_wins(write):
    table = read_file(write(heading="date,product,quantity,price,Paid on"))
    assert find_columns(table, {"date": "Paid on"})["date"] == "Paid on"
    with pytest.raises(InputError, match='no column "Sold"'):
        find_columns(table, {"date": "Sold"})


def test_missing_column_lists_what_the_file_has(write):
    table = read_file(write(heading="date;product;quantity;price"))
    with pytest.raises(InputError, match=r"date, product, quantity, price\. The file has: date;"):
        find_columns(table, {})
