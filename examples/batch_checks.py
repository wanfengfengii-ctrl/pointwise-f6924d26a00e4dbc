import unittest

from tests.browser import WorkbenchCase, process_browser, scene_document


FORWARD_ROWS = "r1 | B | row r3\nr2 | B | set red\nr3 | C | row r2"


class BatchTest(WorkbenchCase):
    def submit_batch(self, page, rows):
        form = page.forms["batch"]
        self.assertEqual((form.method, form.action), ("POST", "/batches"))
        return self.browser.submit(form, rows=rows)

    def issued_ids(self, page, *names):
        self.assertEqual(page.status, 200, page.body)
        issued = {name: int(page.nodes[f"batch-row-{name}"]["data-action"]) for name in names}
        self.assertTrue(all(number > 0 for number in issued.values()))
        self.assertEqual(len(set(issued.values())), len(names))
        return issued

    def forward_group(self):
        opened = self.open()
        prior = self.browser.submit(opened.forms["set-B"], color="blue")
        self.assertGreater(prior.accepted_id(), 0)
        batch = self.submit_batch(prior, FORWARD_ROWS)
        ids = self.issued_ids(batch, "r1", "r2", "r3")
        self.assertEqual(batch.action_count(), 4)
        self.assertEqual(batch.colors(), {"A": "white", "B": "red", "C": "red"})
        self.assertEqual(batch.lamps["B"]["data-action"], str(ids["r2"]))
        self.assertEqual(batch.lamps["C"]["data-action"], str(ids["r3"]))
        self.assert_receipt("dress", ids["r1"], kind="sample", lamp="B", color="red", source=ids["r3"])
        self.assert_receipt("dress", ids["r2"], kind="set", lamp="B", color="red")
        self.assert_receipt("dress", ids["r3"], kind="sample", lamp="C", color="red", source=ids["r2"])
        return batch, ids

    def test_forward_sources_and_recap(self):
        batch, ids = self.forward_group()
        with process_browser(self.db_path) as reopened:
            preview = reopened.preview("dress")
            self.assertEqual(preview.status, 200, preview.body)
            self.assertEqual(preview.lamps, batch.lamps)
            recap = reopened.submit(preview.forms["close"])
            self.assertEqual(recap.status, 200, recap.body)
            self.assertEqual(recap.lamps, batch.lamps)
            rejected = reopened.submit(batch.forms["batch"], rows=FORWARD_ROWS)
            self.assertEqual(rejected.status, 409, rejected.body)
            self.assertEqual(rejected.action_count(), 4)
        with process_browser(self.db_path) as reopened:
            self.assertEqual(reopened.recap("dress").body, recap.body)
            receipt = reopened.receipt("dress", ids["r1"]).nodes["receipt"]
            self.assertEqual((receipt["data-source"], receipt["data-state"]), (str(ids["r3"]), "effective"))
        print(f"逐行原号 {ids}。第 1 行取自 #{ids['r3']}，第 3 行取自 #{ids['r2']}。"
              f"重开复领的收场单中，B 灯记 #{recap.lamps['B']['data-action']}。")

    def test_override_and_withdrawal(self):
        batch, ids = self.forward_group()
        later = self.browser.submit(batch.forms["set-B"], color="blue")
        latest_id = later.accepted_id()
        self.assertEqual(later.colors()["B"], "blue")
        self.assertEqual(later.lamps["B"]["data-action"], str(latest_id))
        restored = self.browser.submit(later.forms["withdraw-B"])
        self.assertEqual(restored.status, 200, restored.body)
        self.assertEqual(restored.lamps["B"]["data-action"], str(ids["r2"]))
        current = self.browser.submit(restored.forms["withdraw-C"])
        self.assertEqual(current.status, 200, current.body)
        self.assertEqual(current.colors(), {"A": "white", "B": "red", "C": "white"})
        self.assertEqual(current.lamps["B"]["data-action"], str(ids["r2"]))
        self.assert_receipt("dress", ids["r1"], kind="sample", lamp="B", color="red", source=ids["r3"], state="withdrawn")
        self.assert_receipt("dress", ids["r3"], kind="sample", lamp="C", color="red", source=ids["r2"], state="withdrawn")

    def assert_batch_rejected(self, rejected, prior, status, row):
        self.assertEqual(rejected.status, status, rejected.body)
        result = rejected.nodes[f"batch-row-{row}"]
        self.assertFalse(result.get("data-action"), rejected.body)
        self.assertEqual(rejected.lamps, prior.lamps)
        self.assertEqual(rejected.action_count(), prior.action_count())
        current = self.browser.preview(prior.nodes["preview"]["data-rehearsal"])
        self.assertEqual(current.lamps, prior.lamps)
        self.assertEqual(current.action_count(), prior.action_count())

    def test_bad_group_leaves_original_effects(self):
        restricted = scene_document()
        restricted["lamps"][2]["allowed"] = ["white"]
        issued = self.browser.publish(restricted)
        self.assertEqual(issued.status, 201, issued.body)
        opened = self.open(revision_id=int(issued.nodes["scene-output"]["data-revision"]))
        self.assertEqual(self.browser.publish(scene_document()).status, 201)
        prior = self.browser.submit(opened.forms["set-B"], color="blue")
        original_id = prior.accepted_id()
        self.assert_batch_rejected(self.submit_batch(prior, FORWARD_ROWS), prior, 422, "r3")
        missing = "saved | B | set red\nmissing | C | row absent"
        self.assert_batch_rejected(self.submit_batch(prior, missing), prior, 422, "missing")
        cycle = "cycle-a | A | row cycle-b\ncycle-b | B | row cycle-a"
        cyclic = self.submit_batch(prior, cycle)
        participant = "cycle-a" if "batch-row-cycle-a" in cyclic.nodes else "cycle-b"
        self.assert_batch_rejected(cyclic, prior, 422, participant)
        self.assert_receipt("dress", original_id, kind="set", lamp="B", color="blue")

    def test_saved_form_checks_exact_old_source(self):
        opened = self.open()
        first = self.browser.submit(opened.forms["set-A"], color="red")
        old_id = first.accepted_id()
        replacement = self.browser.submit(first.forms["set-A"], color="red")
        new_id = replacement.accepted_id()
        saved = replacement.forms["batch"]
        rows = f"first | B | set blue\nthen | C | action {old_id}"
        accepted = self.browser.submit(saved, rows=rows)
        ids = self.issued_ids(accepted, "first", "then")
        self.assert_receipt("dress", ids["then"], kind="sample", lamp="C", color="red", source=old_id)
        prior = self.browser.submit(first.forms["withdraw-A"])
        self.assertEqual(prior.status, 200, prior.body)
        self.assertEqual(prior.colors()["A"], "red")
        self.assertEqual(prior.lamps["A"]["data-action"], str(new_id))
        self.assert_batch_rejected(self.browser.submit(saved, rows=rows), prior, 409, "then")


if __name__ == "__main__":
    unittest.main(verbosity=2)
