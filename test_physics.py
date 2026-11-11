import unittest

from physics import STEP, Match, Ship, V, cross, intersection


class FlightTests(unittest.TestCase):
    def test_jet_cutoff_preserves_drift_and_spin(self):
        ship = Ship((0, 0), 0, 'Test', 0)
        ship.toggle(1)
        ship.step(STEP)
        velocity, spin, position, angle = V(ship.velocity), ship.spin, V(ship.position), ship.angle
        self.assertGreater(velocity.x, 0)
        self.assertGreater(spin, 0)
        ship.active.clear()
        ship.step(0.25)
        self.assertEqual(ship.velocity, velocity)
        self.assertEqual(ship.spin, spin)
        self.assertLess(ship.position.distance_to(position + velocity * 0.25), 1e-10)
        self.assertAlmostEqual(ship.angle, angle + spin * 0.25)

    def test_symmetric_boosters_have_zero_net_torque(self):
        ship = Ship((0, 0), 0, 'Test', 0)
        ship.active = {1, 2}
        ship.step(STEP)
        self.assertGreater(ship.velocity.x, 0)
        self.assertAlmostEqual(ship.spin, 0)

    def test_breakup_preserves_rigid_body_state_and_momentum(self):
        ship = Ship((29, -14), 0.73, 'Test', 0)
        ship.velocity = V(1.4, -2.5)
        ship.spin = 1.4
        ship.active = {1, 2, 3, 4}
        core = ship.world((0, 0))
        origin = V(ship.position)
        momentum = ship.velocity * ship.mass
        angular_momentum = ship.inertia * ship.spin
        (fragment,) = ship.detach('port')
        bodies = (ship, fragment)
        total_momentum = sum((body.mass * body.velocity for body in bodies), V())
        total_angular_momentum = sum(
            body.inertia * body.spin + cross(body.position - origin, body.mass * body.velocity)
            for body in bodies
        )
        self.assertLess(core.distance_to(ship.world((0, 0))), 1e-10)
        self.assertLess(momentum.distance_to(total_momentum), 1e-9)
        self.assertAlmostEqual(angular_momentum, total_angular_momentum)
        self.assertEqual(ship.active, {2, 4})
        ship.toggle(1)
        self.assertEqual(ship.active, {2, 4})

    def test_one_booster_now_produces_side_effects(self):
        ship = Ship((0, 0), 0, 'Test', 0)
        ship.detach('port')
        ship.toggle(2)
        ship.step(STEP)
        self.assertGreater(ship.velocity.x, 0)
        self.assertLess(ship.spin, 0)

    def test_fast_shot_crossing_is_detected_between_endpoints(self):
        self.assertAlmostEqual(intersection(V(-5, 0), V(5, 0), 1), 0.4)
        self.assertIsNone(intersection(V(-5, 2), V(5, 2), 1))

    def test_free_fire_blasts_off_a_booster(self):
        match = Match(practice=True)
        match.fire_order = True
        for _ in range(144):
            match.step()
        self.assertTrue(match.enemy.alive)
        self.assertNotIn('port', match.enemy.armor)
        self.assertTrue(any(part.key == 'port' for part in match.fragments))


if __name__ == '__main__':
    unittest.main()
