import unittest

from stage148_java_exit import candidates

TIME = 1796170441109
PACKAGE = "com.exvius.offline.test"


def line(msg, pid=15, tid=19, clock="1796170440.350"):
    return f"{clock} {pid} {tid} E AndroidRuntime: {msg}\n".encode()


def fatal(package=PACKAGE, clock="1796170440.350"):
    return [line("FATAL EXCEPTION: PRIVATE_THREAD", clock=clock),
            line(f"Process: {package}, PID: 15", clock=clock)]


class JavaExitTests(unittest.TestCase):
    def test_epoch_chain_and_redaction(self):
        data = fatal() + [line("java.lang.RuntimeException: PRIVATE_DATA"),
                          line("    at com.exvius.local.Game.open(PRIVATE.java:27)"),
                          line("Caused by: java.lang.NullPointerException: PRIVATE"),
                          line("    at com.exvius.local.Menu.<init>(PRIVATE.java:3)")]
        events = candidates(data, TIME)
        self.assertEqual(events, [{"fatal_ms": 1796170440350, "exceptions": [
            {"type": "java.lang.RuntimeException", "frames": ["com.exvius.local.Game.open"]},
            {"type": "java.lang.NullPointerException", "frames": ["com.exvius.local.Menu.<init>"]}]}])
        self.assertNotIn("PRIVATE", repr(events))

    def test_foreign_pid_process_thread_or_time(self):
        for data in [fatal("com.other"), fatal(PACKAGE + ":child"),
                     fatal(clock="1795938432.138"),
                     [line("FATAL EXCEPTION: main"), line(f"Process: {PACKAGE}, PID: 17")],
                     [line("FATAL EXCEPTION: main"), line(f"Process: {PACKAGE}, PID: 15", tid=20)]]:
            self.assertEqual(candidates(data, TIME), [])

    def test_preserve_multiple_candidates_and_partial_stack(self):
        data = fatal() + [line("java.lang.IllegalStateException")] + fatal(clock="1796170441.001")
        events = candidates(data, TIME)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["exceptions"], [])

    def test_later_restart_and_post_exit_records(self):
        self.assertEqual(candidates(fatal(clock="1796170441.110"), TIME), [])
        data = fatal() + [line("java.lang.Error", clock="1796170441.110")]
        self.assertEqual(candidates(data, TIME)[0]["exceptions"], [])

    def test_suppressed_subtree_does_not_become_primary_cause(self):
        data = fatal() + [line(s) for s in (
            "java.lang.Error", "\tat pkg.Main.run(Main.java:1)",
            "\tSuppressed: java.io.IOException", "\t\tat pkg.Cleanup.run(Cleanup.java:2)",
            "\tCaused by: java.io.EOFException", "\t\tat pkg.Io.close(Io.java:3)",
            "Caused by: java.lang.NullPointerException", "\tat pkg.Other.get(Other.java:4)")]
        self.assertEqual(candidates(data, TIME)[0]["exceptions"], [
            {"type": "java.lang.Error", "frames": ["pkg.Main.run"]},
            {"type": "java.lang.NullPointerException", "frames": ["pkg.Other.get"]}])

    def test_timestamp_and_thread_isolation(self):
        data = fatal() + [line("java.lang.Error", tid=20),
                          line("java.lang.Error", pid=16),
                          line("java.lang.Error", clock="1796170449.000")]
        self.assertEqual(candidates(data, TIME)[0]["exceptions"], [])


if __name__ == "__main__":
    unittest.main()
