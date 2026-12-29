import sqlite3
import unittest
from research_audit import audit


class Audit(unittest.TestCase):
    def test_boundaries_review_counts_and_isolation(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.executescript("""
        create table runs(id,goal,src);
        create table tasks(r,k,state,output);
        insert into runs values('a','research','https://herox.com/');
        insert into tasks values
          ('a','survey_1','done','tax.com'),
          ('a','idea_0_a','done','https://x.com/link'),
          ('a','idea_0_b','ready','tweets'),
          ('b','survey_2','done','tweets'),
          ('a','director_1','done','{"action":"test","idea":"idea_0_a"}'),
          ('a','challenge_1_1','done','{"decision":"revise"}'),
          ('a','challenge_1','done','{"decision":"approve"}');
        """)
        result = audit(c,'a',['X.com','tweets'])
        self.assertEqual(result['stages']['brief']['matches'],[])
        self.assertEqual(result['stages']['survey']['matches'],[])
        self.assertEqual(result['stages']['idea']['matches'],['idea_0_a'])
        self.assertEqual(result['director_test_choices'],['idea_0_a'])
        self.assertEqual(result['design_reviews'],dict(approve=1,revise=1))
