import multiprocessing
import os
import signal
import subprocess
import sys
import threading
import time
import unittest

from helpers import SRC, FakeCar
from car_link import CAR, STOP, CarLink, Watchdog, build_packet, serve, to_car_bytes

GO = (140, 138)


class ProtocolTest(unittest.TestCase):
    def test_packets_equal_the_course_starter_code(self):
        self.assertEqual(build_packet(0x80, 0x80).hex(), "ca47d500000000006680808000008099")
        self.assertEqual(build_packet(0x84, 0x8A).hex(), "ca47d5000000000066848a8000008e99")

    def test_wheel_and_speed_to_bytes(self):
        car = dict(CAR, steering_left=64, steering_center=128, steering_right=192,
                   throttle_start=128, throttle_full=144)
        for wheel, speed, want in [(0, 0, (64, 128)), (50, 60, (128, 138)), (100, 100, (192, 144)),
                                   (55, 30, (134, 133)), (150, 500, (192, 144)), (50, -20, (128, 128))]:
            self.assertEqual(to_car_bytes(wheel, speed, car=car), want)
        self.assertEqual(to_car_bytes(0, 0, True, car), (192, 128))

    def test_calibrated_center_and_throttle_start(self):
        car = dict(CAR, steering_left=60, steering_center=120, steering_right=200,
                   throttle_start=134, throttle_full=144)
        self.assertEqual(to_car_bytes(50, 0, car=car), (120, 128))    # stop is always 128
        self.assertEqual(to_car_bytes(75, 50, car=car), (160, 139))


class WatchdogTest(unittest.TestCase):
    """The rules, with made-up times (no waiting)."""

    def setUp(self):
        self.dog = Watchdog(stale_s=0.3, trip_s=1.0)

    def test_stop_before_the_first_command(self):
        self.assertEqual(self.dog.output(99), STOP)
        self.assertEqual(self.dog.tripped, "")

    def test_short_gap_pauses_then_continues(self):
        self.dog.command(*GO, 0.0, now=0)
        self.assertEqual(self.dog.output(0.29), GO)
        self.assertEqual(self.dog.output(0.31), STOP)
        self.dog.command(*GO, 0.0, now=0.5)
        self.assertEqual(self.dog.output(0.5), GO)

    def test_long_gap_never_continues(self):
        self.dog.command(*GO, 0.0, now=0)
        self.assertEqual(self.dog.output(1.0), STOP)
        self.dog.command(*GO, 0.0, now=1.1)
        self.assertEqual(self.dog.output(1.1), STOP)
        self.assertIn("no new commands", self.dog.tripped)

    def test_fresh_commands_from_old_frames_stop(self):
        self.dog.command(*GO, 0.4, now=0)
        self.assertEqual(self.dog.output(0), STOP)
        for t in (0.2, 0.4, 0.6):                       # commands keep coming, always the same frame
            self.dog.command(*GO, 0.4 + t, now=t)
            self.assertEqual(self.dog.output(t), STOP)
        self.assertIn("frames too old", self.dog.tripped)

    def test_one_udp_error_pauses_then_continues(self):
        self.dog.command(*GO, 0.0, now=0)
        self.dog.sent(False, 0)
        self.assertEqual(self.dog.output(0.05), STOP)
        self.dog.sent(True, 0.05)
        self.assertEqual(self.dog.output(0.1), GO)

    def test_long_udp_failure_never_continues(self):
        for t in (0, 0.5, 1.0):
            self.dog.command(*GO, 0.0, now=t)
            self.dog.sent(False, t)
            self.dog.output(t)
        self.dog.sent(True, 1.05)                       # the WiFi is back
        self.dog.command(*GO, 0.0, now=1.05)
        self.assertEqual(self.dog.output(1.05), STOP)
        self.assertIn("cannot send", self.dog.tripped)


class BrokenSocket:
    """A socket whose network can be switched off."""

    def __init__(self):
        self.down, self.sent = False, []

    def sendto(self, packet, addr):
        if self.down:
            raise OSError(101, "Network is unreachable")
        self.sent.append((packet[9], packet[10]))


class ServeWithBrokenNetworkTest(unittest.TestCase):
    def run_outage(self, seconds):
        """Drive, network down for some seconds, network back, drive on. Packets after the outage."""
        ours, theirs = multiprocessing.Pipe()
        sock = BrokenSocket()
        loop = threading.Thread(target=serve, args=(theirs, sock, None, {"stale_s": 0.3, "trip_s": 0.6}))
        loop.start()

        def drive(duration):
            end = time.monotonic() + duration
            while time.monotonic() < end:
                ours.send((*GO, 0.0))
                time.sleep(0.02)
        drive(0.3)
        self.assertEqual(sock.sent[-1], GO)
        sock.down = True
        drive(seconds)
        sock.sent.clear()
        sock.down = False
        drive(0.4)
        after = list(sock.sent)
        ours.send(None)
        loop.join(3)
        self.assertFalse(loop.is_alive())
        self.assertEqual(sock.sent[-10:], [STOP] * 10)
        return after

    def test_sending_survives_a_short_outage(self):       # regression: one error used to kill the sender
        after = self.run_outage(0.2)
        self.assertEqual(after[0], STOP)
        self.assertEqual(after[-1], GO)

    def test_no_movement_after_a_long_outage(self):
        after = self.run_outage(0.9)
        self.assertGreater(len(after), 3)
        self.assertEqual(set(after), {STOP})


DRIVER = """
import sys, time
sys.path.insert(0, {src!r})
from car_link import CarLink
if __name__ == "__main__":
    link = CarLink("127.0.0.1", {port}, False)
    print("up", link.process.pid, flush=True)
    while True:
        link.set(140, 138, 0.0)
        time.sleep(0.04)
"""


class RealProcessTest(unittest.TestCase):
    def setUp(self):
        self.car = FakeCar()

    def tearDown(self):
        self.car.close()

    def test_normal_drive_and_stop(self):
        link = CarLink("127.0.0.1", self.car.port, False)
        for _ in range(10):
            link.set(*GO, 0.0)
            time.sleep(0.04)
        self.assertTrue(self.car.moving())
        self.assertEqual(link.tripped(), "")
        self.assertTrue(link.stop_car())
        time.sleep(0.05)
        self.assertEqual([p[1:] for p in self.car.got[-10:]], [STOP] * 10)
        self.assertEqual(self.car.bad, 0)

    def test_frozen_processing_loop(self):
        link = CarLink("127.0.0.1", self.car.port, False)
        link.set(*GO, 0.0)
        self.assertIsNotNone(self.car.wait(self.car.moving, 1))
        took = self.car.wait(lambda: not self.car.moving(), 2)     # we never send another command
        self.assertIsNotNone(took)
        self.assertLess(took, 0.6)
        time.sleep(1.0)
        link.set(*GO, 0.0)                                         # the loop wakes up - too late
        time.sleep(0.2)
        self.assertFalse(self.car.moving())
        self.assertIn("TRIPPED", link.tripped())
        self.assertTrue(link.stop_car())

    def test_dead_watchdog_is_noticed_and_the_car_still_stops(self):
        link = CarLink("127.0.0.1", self.car.port, False)
        link.set(*GO, 0.0)
        self.assertIsNotNone(self.car.wait(self.car.moving, 1))
        link.process.kill()
        link.process.join(2)
        self.assertIn("TRIPPED", link.tripped())
        self.assertTrue(link.stop_car())
        time.sleep(0.05)
        self.assertFalse(self.car.moving())

    def driver(self):
        p = subprocess.Popen([sys.executable, "-c", DRIVER.format(src=str(SRC), port=self.car.port)],
                             stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        p.stdout.readline()
        self.assertIsNotNone(self.car.wait(self.car.moving, 3))
        return p

    def test_driving_program_is_killed(self):
        self.driver().kill()
        took = self.car.wait(lambda: not self.car.moving(), 2)
        self.assertIsNotNone(took)
        self.assertLess(took, 0.6)

    @unittest.skipUnless(hasattr(signal, "SIGSTOP"), "needs Linux/Mac signals")
    def test_whole_driving_program_is_frozen(self):
        p = self.driver()
        os.kill(p.pid, signal.SIGSTOP)                             # freezes all its threads
        took = self.car.wait(lambda: not self.car.moving(), 2)
        self.assertIsNotNone(took)
        self.assertLess(took, 0.6)
        time.sleep(1.0)
        os.kill(p.pid, signal.SIGCONT)                             # wakes up and wants to drive on
        time.sleep(0.4)
        self.assertFalse(self.car.moving())


if __name__ == "__main__":
    unittest.main()
