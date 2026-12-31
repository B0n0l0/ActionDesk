import json, tempfile, threading, unittest, sqlite3
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import app

class ActionDeskTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = patch.object(app, "DB", Path(self.tmp.name)/"test.sqlite3")
        self.p.start()
        self.addCleanup(self.p.stop)
        self.server = app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, route, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        return urlopen(Request(self.url+route,data=data,headers={"Content-Type":"application/json"}))

    def test_home_and_three_notes(self):
        with self.call("/") as res:
            self.assertIn(b"Analyse with local AI",res.read())
        fixtures = [
            ("01-event.txt","Mina will send the venue checklist by 2027-01-05.","Mina","2027-01-05","Send venue checklist"),
            ("02-home.txt","Book a plumber once quotes arrive; nobody was assigned.","Alex","2027-01-03","Book plumber"),
            ("03-study.txt","Zola will share the exercises by 2027-01-07.","Zola","2027-01-07","Share exercises")
        ]
        for file,evidence,owner,due,title in fixtures:
            note=(app.ROOT/"samples"/file).read_text()
            model={"message":{"content":json.dumps(dict(summary="Fictional test note",tasks=[dict(title=title,
                   owner=owner,due=due,evidence=evidence,priority="normal"),
                   dict(title="Invented task",evidence="Not in any note.")]))}}
            import io
            with patch.object(app,"urlopen",return_value=io.BytesIO(json.dumps(model).encode())) as fake:
                obj=json.load(self.call("/extract",dict(note=note)))
                self.assertEqual(json.loads(fake.call_args.args[0].data)["messages"][1]["content"],note)
            self.assertEqual(len(obj["tasks"]),1)
            self.assertEqual(obj["tasks"][0]["owner"], None if file=="02-home.txt" else owner)
            self.assertEqual(obj["tasks"][0]["due"], None if file=="02-home.txt" else due)
            for _ in range(2):
                self.assertTrue(json.load(self.call("/save",{**obj,"note":note}))["ok"])
        tasks=json.load(self.call("/tasks"))
        self.assertEqual([r["due"] for r in tasks],["2027-01-05","2027-01-07",None])
        self.assertTrue(json.load(self.call("/status",dict(id=tasks[0]["id"],done=True)))["ok"])
        self.assertTrue(json.load(self.call("/tasks"))[-1]["done"])

    def test_invalid_calendar_date(self):
        note="Mina will send the file by 2027-02-30."
        task=dict(title="Send file",evidence=note,owner="Mina",due="2027-02-30")
        self.assertIsNone(app.validate(note,{"tasks":[task]})["tasks"][0]["due"])

    def test_date_must_be_a_separate_token(self):
        note="The reference code is 2027-01-051."
        task=dict(title="Check code",evidence=note,due="2027-01-05")
        self.assertIsNone(app.validate(note,{"tasks":[task]})["tasks"][0]["due"])

    def test_candidate_planned_date_cannot_be_supplied_by_model(self):
        note = "Check the printer."
        proposed = {"tasks": [dict(title=note,evidence=note,due="2027-01-01",planned="2027-01-01")]}
        task = app.validate(note,proposed)["tasks"][0]
        self.assertIsNone(task["due"])
        self.assertNotIn("planned",task)

    def test_plan_date_saved_separately_and_deduplication_preserved(self):
        note = "Check the printer."
        base = dict(title=note,evidence=note,due=None,planned="2027-01-02")
        for _ in range(2):
            self.assertTrue(json.load(self.call("/save",{"note":note,"tasks":[base]}))["ok"])
        rows = json.load(self.call("/tasks"))
        self.assertEqual(len(rows),1)
        self.assertIsNone(rows[0]["due"])
        self.assertEqual(rows[0]["planned"],"2027-01-02")
        self.assertTrue(json.load(self.call("/status",{"id":rows[0]["id"],"done":True}))["ok"])
        self.assertEqual(json.load(self.call("/tasks"))[0]["planned"],"2027-01-02")

    def test_invalid_or_conflicting_plan_is_not_persisted(self):
        note = "Check the printer by 2027-01-03."
        for due, planned in [(None,"2027-02-30"),(None,"tomorrow"),("2027-01-03","2027-01-02")]:
            with self.assertRaises(HTTPError) as err:
                self.call("/save",{"note":note,"tasks":[dict(title=note,evidence=note,due=due,planned=planned)]})
            self.assertEqual(err.exception.code,400)
        self.assertEqual(json.load(self.call("/tasks")),[])

    def test_old_database_additive_migration(self):
        with sqlite3.connect(app.DB) as cx:
            cx.execute("""CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,title TEXT NOT NULL,evidence TEXT NOT NULL,owner TEXT,due TEXT,
                priority TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0,UNIQUE(title,evidence))""")
            cx.execute("INSERT INTO tasks VALUES(37,'Old','Old','Sam','2027-01-03','high',1)")
        row = json.load(self.call("/tasks"))[0]
        self.assertEqual(row,dict(id=37,title="Old",evidence="Old",owner="Sam",due="2027-01-03",
                                  priority="high",done=1,planned=None))

    def test_unplanned_remains_null_and_effective_date_sorts_within_priority(self):
        note = "No date. Another task. Finish by 2027-01-03."
        items = [dict(title="No date",evidence="No date."),
                 dict(title="Another task",evidence="Another task.",planned="2027-01-02"),
                 dict(title="Finish",evidence="Finish by 2027-01-03.",due="2027-01-03")]
        self.assertTrue(json.load(self.call("/save",{"note":note,"tasks":items}))["ok"])
        rows=json.load(self.call("/tasks"))
        self.assertEqual([row["title"] for row in rows],["Another task","Finish","No date"])
        self.assertIsNone(rows[2]["planned"])

    def test_model_proposed_priority_and_explicit_urgency(self):
        note = ("Restore the critical service. Send the routine update. "
                "Sort old files when convenient. This is not urgent. "
                "Review the incident. This is urgent. "
                "Check the urgent alert. Schedule a team catch-up. "
                "Update the reference code 2027-01-051. "
                "File the non-urgent invoice. Review optional report.")
        entries = [
            ("Restore the critical service.", "high", None, "high"),
            ("Send the routine update.", "normal", None, "normal"),
            ("Sort old files when convenient.", "low", None, "low"),
            ("Review the incident.", "normal", None, "high"),
            ("Check the urgent alert.", "low", None, "high"),
            ("Schedule a team catch-up.", "invalid", None, "normal"),
            ("Update the reference code 2027-01-051.", "normal", "2027-01-05", "normal"),
            ("File the non-urgent invoice.", "high", None, "normal"),
            ("Review optional report.", "low", None, "low")
        ]
        proposal = dict(summary="Fictional", tasks=[
            dict(title=title, evidence=title, priority=priority, due=due)
            for title, priority, due, expected in entries])
        mock = {"message":{"content":json.dumps(proposal)}}
        import io
        with patch.object(app,"urlopen",return_value=io.BytesIO(json.dumps(mock).encode())):
            result=json.load(self.call("/extract", {"note":note}))
        self.assertEqual([row["priority"] for row in result["tasks"]],
                         [expected for _,_,_,expected in entries])
        self.assertTrue(all(row["due"] is None for row in result["tasks"]))
        self.assertTrue(json.load(self.call("/tasks"))==[])
        # User review may override even the urgent suggestion.
        reviewed=result["tasks"][4]
        reviewed["priority"]="normal"
        self.assertTrue(json.load(self.call("/save",{"note":note,"tasks":[reviewed]}))["ok"])
        self.assertEqual(json.load(self.call("/tasks"))[0]["priority"],"normal")

    def test_priority_precedes_dates_and_completed_tasks(self):
        note = ("Normal deadline 2027-01-01. High undated. High planned. "
                "High due 2027-01-05. Low deadline 2026-12-01. Normal undated.")
        entries = [
            ("Normal deadline 2027-01-01.", "normal", "2027-01-01", None),
            ("High undated.", "high", None, None),
            ("High planned.", "high", None, "2027-01-03"),
            ("High due 2027-01-05.", "high", "2027-01-05", None),
            ("Low deadline 2026-12-01.", "low", "2026-12-01", None),
            ("Normal undated.", "normal", None, None),
        ]
        tasks = [dict(title=title, evidence=title, priority=priority, due=due, planned=planned)
                 for title, priority, due, planned in entries]
        self.assertTrue(json.load(self.call("/save", {"note": note, "tasks": tasks}))["ok"])
        rows = json.load(self.call("/tasks"))
        expected = ["High planned.", "High due 2027-01-05.", "High undated.",
                    "Normal deadline 2027-01-01.", "Normal undated.", "Low deadline 2026-12-01."]
        self.assertEqual([row["title"] for row in rows], expected)
        self.assertIsNone(rows[2]["due"])
        self.assertIsNone(rows[2]["planned"])
        first = rows[0]["id"]
        self.assertTrue(json.load(self.call("/status", {"id": first, "done": True}))["ok"])
        rows = json.load(self.call("/tasks"))
        self.assertEqual([row["title"] for row in rows], expected[1:] + expected[:1])
        self.assertTrue(json.load(self.call("/status", {"id": first, "done": False}))["ok"])
        self.assertEqual([row["title"] for row in json.load(self.call("/tasks"))], expected)

    def test_priority_date_ties_keep_newest_id_first(self):
        note = "Due task 2027-01-02. Planned task. Older undated. Newer undated."
        items = [
            dict(title="Due task", evidence="Due task 2027-01-02.", due="2027-01-02", priority="high"),
            dict(title="Planned task", evidence="Planned task.", planned="2027-01-02", priority="high"),
            dict(title="Older undated", evidence="Older undated.", priority="high"),
            dict(title="Newer undated", evidence="Newer undated.", priority="high")
        ]
        self.assertTrue(json.load(self.call("/save", {"note": note, "tasks": items}))["ok"])
        rows = json.load(self.call("/tasks"))
        self.assertEqual([row["title"] for row in rows],
                         ["Planned task", "Due task", "Newer undated", "Older undated"])

if __name__ == "__main__":
    unittest.main()
