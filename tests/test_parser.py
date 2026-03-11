import unittest

from app.domain.parsers import (
    parse_money_quick,
    parse_online_block,
    parse_pasted_block,
    parse_pasted_line,
    parse_return_block,
    to_calculate_money,
    to_int_safe,
)


class ParserTests(unittest.TestCase):
    def test_parse_money_quick_valid(self):
        self.assertEqual(parse_money_quick("2"), 2000)
        self.assertEqual(parse_money_quick("16"), 16000)
        self.assertEqual(parse_money_quick("21.000"), 21000)
        self.assertEqual(parse_money_quick("4k"), 4000)

    def test_parse_money_quick_invalid_returns_int_zero(self):
        value = parse_money_quick("abc")
        self.assertEqual(value, 0)
        self.assertIsInstance(value, int)
        self.assertNotIsInstance(value, bool)

    def test_parse_pasted_block_inherits_name_and_cccd(self):
        text = "Nguyen Van A\tCMND\t012345678901-01/01\t1\t20k\n" "\tHo khau\t\t2\t24k\n"
        rows = parse_pasted_block(text)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["fullname"], "Nguyen Van A")
        self.assertEqual(rows[1]["fullname"], "Nguyen Van A")
        self.assertEqual(rows[1]["cccd_dm"], "012345678901-01/01")
        self.assertEqual(rows[1]["don_gia"], 24000)

    def test_parse_online_block_rejects_cccd_column(self):
        with self.assertRaises(ValueError):
            parse_online_block("Nguyen Van A\tCMND\t012345678901-01/01\t1\t20k")

    def test_parse_return_block_ck_detection(self):
        rows = parse_return_block("Nguyen Van B\tCMND\t1\t20k\tCK")
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["ck"])
        self.assertEqual(rows[0]["don_gia"], 20000)

    def test_parse_pasted_block_invalid_quantity(self):
        with self.assertRaises(ValueError):
            parse_pasted_block("Nguyen Van C\tCMND\t012345678901-01/01\tabc\t20k")

    def test_parse_online_block_accepts_pipe_delimiter(self):
        rows = parse_online_block("Nguyen Van D | CMND |  | 2 | 15k")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["so_ban"], 2)
        self.assertEqual(rows[0]["don_gia"], 15000)

    def test_parse_return_block_without_ck(self):
        rows = parse_return_block("Nguyen Van E\tCMND\t1\t20k\t")
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["ck"])

    def test_parse_pasted_line_success(self):
        row = parse_pasted_line("Nguyen Van F  CMND  012345678901-02/02  2   40k")
        self.assertEqual(row["fullname"], "Nguyen Van F")
        self.assertEqual(row["so_ban"], 2)
        self.assertEqual(row["don_gia"], 40000)

    def test_parse_pasted_line_requires_cccd_separator(self):
        with self.assertRaises(ValueError):
            parse_pasted_line("Nguyen Van F  CMND  012345678901  2   40k")

    def test_to_calculate_money(self):
        self.assertEqual(to_calculate_money(2000, 1), 1)
        self.assertEqual(to_calculate_money(4000, 1), 2)
        self.assertEqual(to_calculate_money(12000, 2), 4)

    def test_to_int_safe(self):
        self.assertEqual(to_int_safe("12.345"), 12345)
        self.assertEqual(to_int_safe("abc"), 0)


if __name__ == "__main__":
    unittest.main()
