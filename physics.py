"""Planar rigid-body simulation. Distances, masses and time use SI units."""

from dataclasses import dataclass
from math import atan2, pi, sqrt

from pygame import Vector2 as V


STEP = 1 / 120
SHOT_SPEED = 78.0
SHOT_MASS = 1.2
SHOT_INTERVAL = 0.24


def cross(a, b):
    return a.x * b.y - a.y * b.x


def perpendicular(v):
    return V(-v.y, v.x)


def rotate(v, radians):
    return v.rotate_rad(radians)


def wrap(angle):
    return (angle + pi) % (2 * pi) - pi


@dataclass(frozen=True)
class ModuleSpec:
    title: str
    center: tuple[float, float]
    radius: float
    mass: float
    armor: int


MODULES = {
    'core': ModuleSpec('Core', (0, 0), 0.94, 420, 9),
    'port': ModuleSpec('Port booster', (-0.45, -1.69), 0.78, 175, 3),
    'starboard': ModuleSpec('Starboard booster', (-0.45, 1.69), 0.78, 175, 3),
    'nose': ModuleSpec('Nose and pulse cannon', (1.72, 0), 0.76, 140, 4),
    'tail': ModuleSpec('Tail assembly', (-1.66, 0), 0.65, 100, 3),
}


@dataclass(frozen=True)
class Jet:
    module: str
    mount: tuple[float, float]
    force: tuple[float, float]


# Positive body X points out the nose. Positive body Y points to starboard.
JETS = {
    1: Jet('port', (-1.18, -1.69), (1750, 0)),
    2: Jet('starboard', (-1.18, 1.69), (1750, 0)),
    3: Jet('port', (0.27, -1.69), (-1450, 0)),
    4: Jet('starboard', (0.27, 1.69), (-1450, 0)),
    5: Jet('nose', (1.72, -0.66), (0, 1120)),
    6: Jet('nose', (1.72, 0.66), (0, -1120)),
    7: Jet('tail', (-1.66, -0.59), (0, 1120)),
    8: Jet('tail', (-1.66, 0.59), (0, -1120)),
}


def module_inertia(spec):
    # Each module is approximated by a uniform disc in the plane of flight.
    return 0.5 * spec.mass * spec.radius ** 2


class Body:
    def __init__(self, position, angle=0.0):
        self.position = V(position)
        self.velocity = V()
        self.angle = angle
        self.spin = 0.0
        self.mass = 0.0
        self.inertia = 0.0

    def velocity_at(self, point):
        return self.velocity + self.spin * perpendicular(point - self.position)

    def impulse(self, impulse, point):
        self.velocity += impulse / self.mass
        self.spin += cross(point - self.position, impulse) / self.inertia

    def integrate(self, dt):
        self.position += self.velocity * dt
        self.angle = wrap(self.angle + self.spin * dt)


class Ship(Body):
    def __init__(self, position, angle, name, side):
        super().__init__(position, angle)
        self.name = name
        self.side = side
        self.armor = {key: spec.armor for key, spec in MODULES.items()}
        self.center = V()
        self.active = set()
        self.cooldown = 0.0
        self.refresh_mass()

    @property
    def alive(self):
        return 'core' in self.armor

    def refresh_mass(self):
        remaining = [MODULES[key] for key in self.armor]
        self.mass = sum(spec.mass for spec in remaining)
        center = sum((spec.mass * V(spec.center) for spec in remaining), V()) / self.mass
        new_position = self.world(center)
        self.velocity = self.velocity_at(new_position)
        self.position = new_position
        self.center = center
        self.inertia = sum(
            module_inertia(spec) + spec.mass * V(spec.center).distance_squared_to(center)
            for spec in remaining
        )

    def world(self, point):
        return self.position + rotate(V(point) - self.center, self.angle)

    def available(self, number):
        return JETS[number].module in self.armor

    def toggle(self, number):
        if number in self.active:
            self.active.remove(number)
        elif self.available(number):
            self.active.add(number)

    def step(self, dt):
        if not self.alive:
            return
        force = V()
        torque = 0.0
        for number in sorted(self.active):
            jet = JETS[number]
            force += V(jet.force)
            torque += cross(V(jet.mount) - self.center, V(jet.force))
        self.velocity += rotate(force, self.angle + self.spin * dt * 0.5) * dt / self.mass
        self.spin += torque * dt / self.inertia
        self.integrate(dt)
        self.cooldown = max(0, self.cooldown - dt)

    def detach(self, key):
        keys = tuple(self.armor) if key == 'core' else (key,)
        fragments = [Fragment(self, part) for part in keys]
        for part in keys:
            del self.armor[part]
        self.active = {number for number in self.active if self.available(number)}
        if self.alive:
            self.refresh_mass()
        return fragments

    def fire(self):
        if 'nose' not in self.armor or self.cooldown > 0:
            return None
        self.cooldown = SHOT_INTERVAL
        muzzle = self.world((2.55, 0))
        relative_velocity = rotate(V(SHOT_SPEED, 0), self.angle)
        shot = Shot(muzzle, self.velocity_at(muzzle) + relative_velocity, self.side)
        self.impulse(-SHOT_MASS * relative_velocity, muzzle)
        return shot


class Fragment(Body):
    def __init__(self, ship, key):
        spec = MODULES[key]
        super().__init__(ship.world(spec.center), ship.angle)
        self.velocity = ship.velocity_at(self.position)
        self.spin = ship.spin
        self.mass = spec.mass
        self.inertia = module_inertia(spec)
        self.key = key
        self.side = ship.side


@dataclass
class Shot:
    position: V
    velocity: V
    side: int
    age: float = 0.0


@dataclass
class Collider:
    body: Body
    key: str
    start: V
    radius: float

    def center(self):
        if isinstance(self.body, Ship):
            return self.body.world(MODULES[self.key].center)
        return self.body.position


def intersection(start, end, radius):
    """Return first hit fraction for a segment relative to a circle at (0, 0)."""
    delta = end - start
    c = start.length_squared() - radius ** 2
    if c <= 0:
        return 0.0
    a = delta.length_squared()
    b = start.dot(delta)
    discriminant = b ** 2 - a * c
    if a == 0 or b >= 0 or discriminant < 0:
        return None
    t = (-b - sqrt(discriminant)) / a
    return t if 0 <= t <= 1 else None


def resolve_contact(a, b):
    center_a, center_b = a.center(), b.center()
    delta = center_b - center_a
    distance = delta.length()
    overlap = a.radius + b.radius - distance
    if overlap <= 0:
        return
    body_a, body_b = a.body, b.body
    normal = delta / distance if distance > 1e-8 else V(1, 0)
    point = center_a + normal * (a.radius - 0.5 * overlap)
    relative = (body_b.velocity_at(point) - body_a.velocity_at(point)).dot(normal)
    inverse_mass = 1 / body_a.mass + 1 / body_b.mass
    if relative < 0:
        resistance = inverse_mass + (
            cross(point - body_a.position, normal) ** 2 / body_a.inertia
            + cross(point - body_b.position, normal) ** 2 / body_b.inertia
        )
        impulse = normal * (-1.24 * relative / resistance)
        body_a.impulse(-impulse, point)
        body_b.impulse(impulse, point)
    correction = normal * (0.64 * max(0, overlap - 0.018) / inverse_mass)
    body_a.position -= correction / body_a.mass
    body_b.position += correction / body_b.mass


class Match:
    def __init__(self, practice=False):
        self.practice = practice
        self.player = Ship((-18, 6), -0.279 if practice else -0.18, 'Your ship', 0)
        self.enemy = Ship((18, -6), pi + 0.15, 'Target' if practice else 'Rival', 1)
        if not practice:
            self.enemy.velocity = V(-0.4, -1.3)
        self.ships = (self.player, self.enemy)
        self.shots = []
        self.fragments = []
        self.effects = []
        self.events = []
        self.elapsed = 0.0
        self.finished_at = None
        self.fire_order = False
        self.next_decision = 0.0

    def fire(self, ship):
        shot = ship.fire()
        if shot:
            self.shots.append(shot)

    def colliders(self):
        return [
            Collider(ship, key, ship.world(MODULES[key].center), MODULES[key].radius)
            for ship in self.ships for key in ship.armor
        ] + [
            Collider(part, part.key, V(part.position), MODULES[part.key].radius)
            for part in self.fragments
        ]

    def impact(self, shot, collider, point):
        body = collider.body
        body.impulse(SHOT_MASS * (shot.velocity - body.velocity_at(point)), point)
        self.effects.append((point, self.elapsed, False))
        if not isinstance(body, Ship):
            return
        key = collider.key
        body.armor[key] -= 1
        if body.armor[key] == 0:
            self.fragments.extend(body.detach(key))
            self.effects.append((point, self.elapsed, True))
            self.events.append((self.elapsed, body.side, key))

    def step(self):
        self.elapsed += STEP
        if not self.practice and self.player.alive and self.enemy.alive and self.elapsed > 2.8:
            self.pilot_enemy()
        if self.fire_order and self.finished_at is None:
            self.fire(self.player)
        colliders = self.colliders()
        for ship in self.ships:
            ship.step(STEP)
        for fragment in self.fragments:
            fragment.integrate(STEP)

        surviving_shots = []
        for shot in self.shots:
            end = shot.position + shot.velocity * STEP
            first = 2.0
            hit = None
            for collider in colliders:
                body = collider.body
                if isinstance(body, Ship):
                    if collider.key not in body.armor:
                        continue
                    if shot.side == body.side and shot.age < 0.07:
                        continue
                fraction = intersection(shot.position - collider.start, end - collider.center(), collider.radius)
                if fraction is not None and fraction < first:
                    first, hit = fraction, collider
            if hit:
                fragments_before = len(self.fragments)
                self.impact(shot, hit, shot.position.lerp(end, first))
                # Later shots in this same tick can hit newly separated modules.
                spawned = self.fragments[fragments_before:]
                colliders.extend(Collider(part, part.key, V(part.position), MODULES[part.key].radius) for part in spawned)
            else:
                shot.position = end
                shot.age += STEP
                if shot.age < 3.4:
                    surviving_shots.append(shot)
        self.shots = surviving_shots

        colliders = self.colliders()
        for index, a in enumerate(colliders):
            for b in colliders[index + 1:]:
                if a.body is not b.body:
                    resolve_contact(a, b)
        self.effects = [effect for effect in self.effects if self.elapsed - effect[1] < 0.65]
        if self.finished_at is None and not all(ship.alive for ship in self.ships):
            self.finished_at = self.elapsed
            self.shots.clear()
            for ship in self.ships:
                ship.active.clear()

    def pilot_enemy(self):
        ship, target = self.enemy, self.player
        offset = target.position - ship.position
        distance = max(0.01, offset.length())
        relative_velocity = target.velocity - ship.velocity
        lead = offset + relative_velocity * (distance / SHOT_SPEED)
        aim_error = wrap(atan2(lead.y, lead.x) - ship.angle)
        if abs(aim_error) < 0.06 and distance < 91:
            self.fire(ship)
        if self.elapsed < self.next_decision:
            return
        self.next_decision = self.elapsed + 0.09
        radial = offset / distance
        strafe = perpendicular(radial) * 3.0
        desired_velocity = target.velocity + strafe + radial * max(-7, min(9, (distance - 28) * 0.52))
        desired_force = rotate((desired_velocity - ship.velocity) * (ship.mass * 0.74), -ship.angle)
        if desired_force.length() > 2750:
            desired_force.scale_to_length(2750)
        desired_torque = ship.inertia * max(-2.4, min(2.4, 5 * aim_error - 3.8 * ship.spin))
        ship.active = allocate(ship, desired_force, desired_torque)


def allocate(ship, force, torque):
    """Choose a binary thruster combination that best matches a target wrench."""
    options = [(0.0, 0.0, 0.0, ())]
    for number, jet in JETS.items():
        if ship.available(number):
            x, y = jet.force
            moment = cross(V(jet.mount) - ship.center, V(jet.force))
            options += [(fx + x, fy + y, t + moment, jets + (number,)) for fx, fy, t, jets in options]
    choice = min(options, key=lambda option: (
        ((option[0] - force.x) / 2250) ** 2
        + ((option[1] - force.y) / 2250) ** 2
        + ((option[2] - torque) / 1600) ** 2
        + 0.035 * len(option[3])
    ))
    return set(choice[3])
