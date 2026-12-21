import unittest
from scripts.aqhi_places import parse, REQUIRED


def directory(codes):
    rows = [{'id':code, 'properties':{'location_id':code, 'location_name_en':'Place '+code}} for code in codes]
    return {'numberMatched':len(rows), 'features':rows}


class DirectoryTest(unittest.TestCase):
    def test_required_examples_present(self):
        self.assertEqual(parse(directory(REQUIRED))['CBUCG'], 'Place CBUCG')

    def test_invalid_directory_requires_review(self):
        for record in [directory(REQUIRED-{'CBUCG'}), directory([*REQUIRED,'CBUCG']),
                       directory([*REQUIRED,'bad']), dict(directory(REQUIRED), numberMatched=500)]:
            with self.assertRaises(ValueError):
                parse(record)
