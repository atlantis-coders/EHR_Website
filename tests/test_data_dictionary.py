"""Keep the documentation honest: data_dictionary.md and ERD.md must match schema.sql.

File:   tests/test_data_dictionary.py   (Role 4: database documentation tests)

Why this test exists
    An earlier data dictionary described columns that were never built (bp_systolic,
    date_given, token_type, ...). Nobody noticed, because nothing compared the document
    with the database. This test makes that comparison automatic: if someone changes
    schema.sql and forgets the documents, or edits a document wrongly, the test fails
    and says exactly what differs.

Run from the project root:

    python -m unittest tests.test_data_dictionary -v

Only the standard library is needed.
"""

import re
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_DIR = ROOT / "database"
SCHEMA_SQL = (DB_DIR / "schema.sql").read_text(encoding="utf-8")
DICTIONARY = (DB_DIR / "data_dictionary.md").read_text(encoding="utf-8")
ERD_MD = (DB_DIR / "ERD.md").read_text(encoding="utf-8")


def read_schema():
    """Ask SQLite itself what the schema contains."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    info, relationships = {}, []
    for t in tables:
        fks = {}
        for _, _, parent, frm, to, _, on_delete, _ in conn.execute(f"PRAGMA foreign_key_list({t})"):
            fks[frm] = (parent, to)
            relationships.append((parent, t, frm, to, on_delete))
        info[t] = [{"name": name, "type": ctype, "required": bool(notnull or pk),
                    "pk": bool(pk), "fk": fks.get(name)}
                   for _, name, ctype, notnull, _, pk in conn.execute(f"PRAGMA table_info({t})")]
    conn.close()
    return info, sorted(relationships)


SCHEMA, RELATIONSHIPS = read_schema()


def dictionary_sections(text):
    """{table: [(column, type, key, required, description), ...]} from the column reference."""
    sections, current = {}, None
    for line in text.splitlines():
        heading = re.match(r"^### \d+\. (\w+)\s*$", line)
        if heading:
            current = heading.group(1)
            sections[current] = []
            continue
        if line.startswith("## "):
            current = None
        row = re.match(r"^\| `(\w+)` \| (\w*) \| (.*?) \| (Yes|No) \| (.*) \|$", line)
        if current and row:
            sections[current].append(row.groups())
    return sections


SECTIONS = dictionary_sections(DICTIONARY)


class TestDataDictionary(unittest.TestCase):
    def test_every_table_has_a_section_and_no_extra_sections(self):
        self.assertEqual(sorted(SECTIONS), sorted(SCHEMA),
                         "tables in data_dictionary.md differ from schema.sql")

    def test_every_column_is_documented_exactly_once(self):
        for table, columns in SCHEMA.items():
            documented = [row[0] for row in SECTIONS[table]]
            with self.subTest(table=table):
                self.assertEqual(sorted(documented), sorted(c["name"] for c in columns),
                                 f"columns of {table} differ between schema.sql and data_dictionary.md")
                self.assertEqual(len(documented), len(set(documented)), "a column is listed twice")

    def test_columns_are_listed_in_schema_order(self):
        for table, columns in SCHEMA.items():
            with self.subTest(table=table):
                self.assertEqual([row[0] for row in SECTIONS[table]], [c["name"] for c in columns])

    def test_types_match_the_schema(self):
        for table, columns in SCHEMA.items():
            for column, row in zip(columns, SECTIONS[table]):
                with self.subTest(table=table, column=column["name"]):
                    self.assertEqual(row[1], column["type"])

    def test_required_flag_matches_not_null(self):
        for table, columns in SCHEMA.items():
            for column, row in zip(columns, SECTIONS[table]):
                with self.subTest(table=table, column=column["name"]):
                    self.assertEqual(row[3] == "Yes", column["required"],
                                     "Required in the dictionary must equal NOT NULL (or primary key)")

    def test_keys_are_marked_correctly(self):
        for table, columns in SCHEMA.items():
            for column, row in zip(columns, SECTIONS[table]):
                key = row[2]
                with self.subTest(table=table, column=column["name"]):
                    self.assertEqual("PK" in key, column["pk"])
                    if column["fk"]:
                        self.assertIn(f"FK to {column['fk'][0]}.{column['fk'][1]}", key)
                    else:
                        self.assertNotIn("FK", key)

    def test_every_column_has_an_explanation(self):
        for table, rows in SECTIONS.items():
            for row in rows:
                with self.subTest(table=table, column=row[0]):
                    self.assertGreater(len(row[4].strip()), 5)

    def test_relationship_table_matches_the_foreign_keys(self):
        documented = []
        for line in DICTIONARY.splitlines():
            row = re.match(r"^\| `(\w+)` \| `(\w+)` \| `(\w+)\.(\w+)` to `(\w+)\.(\w+)` \| .* \| `(\w+(?: \w+)?)` \|$", line)
            if row:
                parent, child, c_table, c_col, p_table, p_col, on_delete = row.groups()
                self.assertEqual((child, parent), (c_table, p_table), f"inconsistent row: {line}")
                documented.append((parent, child, c_col, p_col, on_delete))
        self.assertEqual(sorted(documented), RELATIONSHIPS,
                         "relationships in data_dictionary.md differ from the foreign keys in schema.sql")

    def test_old_draft_names_are_gone(self):
        for stale in ("bp_systolic", "bp_diastolic", "date_given", "token_type", "is_confirmed",
                      "remember_me", "radiology_images", "CURRENT_TIMESTAMP,"):
            with self.subTest(term=stale):
                self.assertNotIn(stale, DICTIONARY)


class TestErdDocument(unittest.TestCase):
    @staticmethod
    def mermaid_block():
        match = re.search(r"```mermaid\n(.*?)```", ERD_MD, re.S)
        assert match, "ERD.md has no mermaid block"
        return match.group(1)

    def test_every_relationship_is_drawn_with_the_right_direction(self):
        block = self.mermaid_block()
        drawn = sorted((p, c) for p, c in re.findall(r"^\s+(\w+) \|\|--o\{ (\w+) :", block, re.M))
        expected = sorted((parent, child) for parent, child, *_ in RELATIONSHIPS)
        self.assertEqual(drawn, expected)

    def test_every_table_has_an_entity_box(self):
        entities = re.findall(r"^\s+(\w+) \{$", self.mermaid_block(), re.M)
        self.assertEqual(sorted(entities), sorted(SCHEMA))

    def test_attributes_exist_and_keys_are_marked_correctly(self):
        block = self.mermaid_block()
        for table, body in re.findall(r"^\s+(\w+) \{\n(.*?)^\s+\}", block, re.S | re.M):
            columns = {c["name"]: c for c in SCHEMA[table]}
            for _, name, marker in re.findall(r"^\s+(\w+) (\w+)(?: (PK|FK|UK))?$", body, re.M):
                with self.subTest(table=table, column=name):
                    self.assertIn(name, columns, f"{table}.{name} is drawn but is not in schema.sql")
                    if marker == "PK":
                        self.assertTrue(columns[name]["pk"])
                    if marker == "FK":
                        self.assertIsNotNone(columns[name]["fk"])

    def test_stated_counts_are_correct(self):
        self.assertIn(f"{len(SCHEMA)} tables, {len(RELATIONSHIPS)} relationships", ERD_MD)

    def test_linked_files_exist(self):
        for name in re.findall(r"\]\(([\w.]+\.(?:md|png|svg|pdf))\)", ERD_MD):
            with self.subTest(file=name):
                self.assertTrue((DB_DIR / name).is_file(), f"ERD.md links to missing file {name}")

    def test_picture_files_are_real_images(self):
        png = (DB_DIR / "erd.png").read_bytes()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"), "erd.png is not a PNG file")
        width = int.from_bytes(png[16:20], "big")
        self.assertGreater(width, 1500, "erd.png is too small to read")
        self.assertIn(b"<svg", (DB_DIR / "erd.svg").read_bytes()[:2000])
        self.assertTrue((DB_DIR / "erd.pdf").read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()