import json
import unittest

from candidate_diagnostics import stack_functions


class StackDiagnosticsTests(unittest.TestCase):
    def test_ordered_threads_without_arguments_or_paths(self):
        raw = '''Thread 7 (Thread 0x1234 (LWP 12) "gateway"):
#0  0xfeed in __futex_abstimed_wait_common64 (private=123) at ./nptl/lock.c:71
#1  ao2_lock (object=0xdead, secret="fixture-token") at /private/build/ao2.c:2
Thread 1 (Thread 0x5678 (LWP 1) "gateway"):
#0  0xbeef in poll () from /lib/libc.so
#1  0x1234 in ?? ()
'''
        result = stack_functions(raw)
        self.assertEqual(result, [["__futex_abstimed_wait_common64", "ao2_lock"], ["poll", "??"]])
        encoded = json.dumps(result)
        for excluded in ("fixture-token", "private", "0x", "LWP", "gateway"):
            self.assertNotIn(excluded, encoded)

    def test_single_thread_and_unsymbolized_frames(self):
        self.assertEqual(stack_functions("#0  0xABCD in ?? ()\n#1  stasis_app_unregister ()\n"),
                         [["??", "stasis_app_unregister"]])

    def test_failed_attach_is_not_an_empty_success(self):
        self.assertEqual(stack_functions("ptrace: Operation not permitted.\nNo stack.\n"), [])


if __name__ == "__main__":
    unittest.main()
