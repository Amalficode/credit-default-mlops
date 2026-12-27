"""Run from the root with python -m unittest automation.test_logic."""
import unittest
from automation.logic import decide


class TriggerTests(unittest.TestCase):
    def setUp(self):
        self.prev = dict(week="W1",batch="x",alarm=None)

    def test_duplicates(self):
        self.assertEqual(decide("W1","x",None,self.prev),[])

    def test_first_cycle(self):
        self.assertEqual(decide("W1",None,None,{}),["weekly"])

    def test_manual(self):
        self.assertEqual(decide("W1","x",None,self.prev,True),["manual"])

    def test_combine(self):
        self.assertEqual(decide("W2","y","active",self.prev),["weekly","new_data","drift"])

    def test_persistent_alert(self):
        self.assertEqual(decide("W1","x","a",dict(self.prev,alarm="a")),[])
