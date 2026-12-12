from botspawn.geometry.pose import Pose, Rx, Rz
from botspawn.geometry.seat import connector_world, seat
from botspawn.geometry.types import PlacedPart


def test_seat_puts_the_connector_frame_on_target(test_table):
    at = Pose(pos=(40, 0, 20), rot=(Rx(180) @ Rz(90)).rot)
    pose = seat(test_table, "2780", 1, at)
    pin = PlacedPart(id="pin", ldraw_id="2780", pose=pose)
    assert connector_world(test_table, pin, 1) == at


def test_seat_defaults_to_the_anchor(test_table):
    at = Pose(pos=(0, 0, 0))
    assert seat(test_table, "32524", None, at) == seat(test_table, "32524", 1, at)


def test_seat_by_a_later_hole(test_table):
    # Beam hole 3 is at x = 40 LDU (80 half-LDU) in the beam's frame.
    pose = seat(test_table, "32524", 3, Pose())
    assert pose.pos == (-80, 0, 0)
