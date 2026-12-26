import unittest

import notas


class Notes(unittest.TestCase):
    def test_midi(self):
        for name, value in (("do4", 60), ("la4", 69), ("fa#4", 66), ("sib3", 58), ("dob4", 59), ("si#3", 60), ("sol3", 55), ("do-1", 0), ("sol9", 127)):
            self.assertEqual(notas.midi(name), value, name)

    def test_not_a_note(self):
        for name in ("", "do", "4", "Do4", "do 4", "h4", "do##4", "do10", "sol#9", "dob-1", "do4\n", "do٤", None, 60, ["do4"]):
            self.assertIsNone(notas.midi(name), name)

    def test_key(self):
        for name, value in (("do mayor", (0, "mayor")), ("re menor", (2, "menor")), ("sib mayor", (10, "mayor")), ("dob mayor", (11, "mayor"))):
            self.assertEqual(notas.key(name), value, name)
        for name in ("do", "do  mayor", "Do mayor", "do dórico", "do4 mayor", "mayor", None, 0):
            self.assertIsNone(notas.key(name), name)

    def test_spoken_goes_back(self):
        for value in range(128):
            self.assertEqual(notas.midi(notas.spoken(value)), value)


if __name__ == "__main__":
    unittest.main()
