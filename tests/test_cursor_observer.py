import unittest

from core import screenact


class CursorObserverTests(unittest.TestCase):
    def tearDown(self):
        screenact.set_cursor_observer(None)

    def test_cursor_observer_receives_real_pointer_position(self):
        seen = []
        screenact.set_cursor_observer(lambda x, y, active: seen.append((x, y, active)))

        screenact._notify_cursor(321, 654)

        self.assertEqual(seen, [(321, 654, True)])

    def test_cursor_observer_failure_does_not_break_actuation(self):
        def broken_observer(*_args):
            raise RuntimeError("overlay unavailable")

        screenact.set_cursor_observer(broken_observer)
        screenact._notify_cursor(10, 20)
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
