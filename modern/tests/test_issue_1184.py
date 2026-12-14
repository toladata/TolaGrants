import pytest

from grants.adapter import partner_rows


def test_valid_column_names():
    def fetch(program_id):
        return {
            "results": [
                {"program_id": 1, "People reached": 100, "count": 50},
                {"program_id": 1, "People reached": 150, "count": 75},
            ]
        }

    program_id = 1
    rows = partner_rows(fetch, program_id)
    assert len(rows) == 2
    assert "People reached" in rows[0]
    assert "count" in rows[0]


def test_invalid_column_names():
    invalid_columns = [" count", "count ", "\tcount", "count\t", " count ", "\t count \t"]

    def fetch(program_id):
        return {
            "results": [
                {"program_id": 1, "People reached": 100, "count": 50},
                {"program_id": 1, "People reached": 150, "count": 75},
            ]
        }

    program_id = 1
    for column in invalid_columns:

        def fetch_with_invalid_column(program_id):
            results = fetch(program_id)
            for row in results["results"]:
                row[column] = row.pop("count")
            return results

        with pytest.raises(ValueError):
            partner_rows(fetch_with_invalid_column, program_id)
