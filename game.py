"""Manual-thruster space combat sandbox for Pygame CE."""

from math import ceil, degrees
from random import Random

import pygame as pg
from pygame import Vector2 as V

from physics import JETS, MODULES, STEP, Match, rotate


SIZE = (1280, 800)
ARENA = pg.Rect(34, 89, 874, 585)
SIDE = pg.Rect(928, 89, 318, 585)
BG = (9, 14, 23)
PANEL = (15, 23, 35)
LINE = (48, 65, 85)
TEXT = (232, 240, 250)
MUTED = (159, 178, 199)
CYAN = (100, 232, 223)
RED = (255, 126, 123)
ORANGE = (255, 187, 110)
COLORS = (CYAN, RED)

# Drawn in local coordinates relative to the module's center.
SHAPES = {
    'core': ((-0.91, -0.63), (0.29, -0.89), (0.73, -0.53), (0.86, 0),
             (0.73, 0.53), (0.29, 0.89), (-0.91, 0.63), (-0.99, 0)),
    'port': ((-0.74, -0.37), (-0.33, -0.62), (0.3, -0.58), (0.73, -0.28),
             (0.73, 0.31), (0.31, 0.54), (-0.74, 0.42)),
    'starboard': ((-0.74, -0.42), (0.31, -0.54), (0.73, -0.31), (0.73, 0.28),
                  (0.3, 0.58), (-0.33, 0.62), (-0.74, 0.37)),
    'nose': ((-0.78, -0.43), (-0.2, -0.61), (0.68, -0.25), (0.81, 0),
             (0.68, 0.25), (-0.2, 0.61), (-0.78, 0.43)),
    'tail': ((-0.59, -0.43), (0.23, -0.59), (0.62, -0.27), (0.62, 0.27),
             (0.23, 0.59), (-0.59, 0.43)),
}


def blend(a, b, amount):
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def pixels(point):
    return round(point[0]), round(point[1])


class Display:
    def __init__(self):
        self.surface = pg.Surface(SIZE)
        self.title = pg.font.SysFont('Bahnschrift,DejaVu Sans', 35, bold=True)
        self.large = pg.font.SysFont('Bahnschrift,DejaVu Sans', 48, bold=True)
        self.body = pg.font.SysFont('Segoe UI,DejaVu Sans', 19)
        self.mono = pg.font.SysFont('Cascadia Mono,Consolas,DejaVu Sans Mono', 17)
        self.small = pg.font.SysFont('Cascadia Mono,Consolas,DejaVu Sans Mono', 14)
        self.center = V()
        self.zoom = 17.0
        rng = Random(24)
        self.stars = [(rng.randrange(ARENA.width), rng.randrange(ARENA.height), rng.random()) for _ in range(370)]

    def text(self, value, position, color=TEXT, font=None, *, anchor='topleft'):
        image = (font or self.small).render(value, True, color)
        self.surface.blit(image, image.get_rect(**{anchor: pixels(position)}))

    def box(self, rect, fill=PANEL, border=LINE, radius=9):
        pg.draw.rect(self.surface, fill, rect, border_radius=radius)
        pg.draw.rect(self.surface, border, rect, 1, border_radius=radius)

    def screen(self, point):
        return V(ARENA.center) + (point - self.center) * self.zoom

    def update_camera(self, match, dt):
        pair = [ship.position for ship in match.ships]
        for side, ship in enumerate(match.ships):
            if not ship.alive:
                core = next(part for part in match.fragments if part.side == side and part.key == 'core')
                pair[side] = core.position
        offset = pair[1] - pair[0]
        scale = min(17.5, ARENA.width / (abs(offset.x) + 15), ARENA.height / (abs(offset.y) + 15))
        weight = min(1.0, 4.5 * dt)
        self.center = self.center.lerp((pair[0] + pair[1]) * 0.5, weight)
        self.zoom += (scale - self.zoom) * weight

    def backdrop(self, elapsed):
        self.surface.fill((9, 16, 27), ARENA)
        for x, y, shine in self.stars:
            point = (ARENA.left + (x - self.center.x * 1.4) % ARENA.width,
                     ARENA.top + (y - self.center.y * 1.4) % ARENA.height)
            pg.draw.circle(self.surface, blend((22, 34, 52), (95, 125, 157), shine ** 4), pixels(point),
                           2 if shine > 0.985 else 1)
        grid_step = 4.0
        while grid_step * self.zoom < 38:
            grid_step *= 2
        spacing = grid_step * self.zoom
        origin = self.screen(V())
        first_x = ARENA.left + (origin.x - ARENA.left) % spacing
        first_y = ARENA.top + (origin.y - ARENA.top) % spacing
        for index in range(ceil(ARENA.width / spacing)):
            x = round(first_x + index * spacing)
            pg.draw.line(self.surface, (24, 37, 53), (x, ARENA.top), (x, ARENA.bottom))
        for index in range(ceil(ARENA.height / spacing)):
            y = round(first_y + index * spacing)
            pg.draw.line(self.surface, (24, 37, 53), (ARENA.left, y), (ARENA.right, y))
        self.text(f'{elapsed:06.1f} s', (ARENA.right - 18, ARENA.top + 18), MUTED, anchor='topright')
        scale_point = V(ARENA.left + 19, ARENA.bottom - 24)
        pg.draw.line(self.surface, MUTED, scale_point, scale_point + V(spacing, 0))
        for offset in (V(), V(spacing, 0)):
            pg.draw.line(self.surface, MUTED, scale_point + offset - V(0, 4), scale_point + offset + V(0, 4))
        self.text(f'{grid_step:g} m', scale_point + V(spacing + 9, -8), MUTED)

    def hull(self, key, center, angle, color, condition=1.0, *, fragment=False):
        vertices = [self.screen(center + rotate(V(point), angle)) for point in SHAPES[key]]
        edge = blend((115, 84, 80), color, condition)
        fill = blend((23, 35, 52), edge, 0.1 if fragment else 0.22)
        pg.draw.polygon(self.surface, fill, vertices)
        pg.draw.polygon(self.surface, edge, vertices, 1 if fragment or self.zoom < 10 else 2)
        point = self.screen(center)
        if key == 'core' and not fragment:
            window = [self.screen(center + rotate(V(local), angle))
                      for local in ((0.48, 0), (-0.04, -0.34), (-0.36, 0), (-0.04, 0.34))]
            pg.draw.polygon(self.surface, blend(BG, color, 0.68), window)
        else:
            pg.draw.circle(self.surface, blend(fill, edge, 0.66), pixels(point), max(1, round(self.zoom * 0.11)))

    def exhaust(self, ship, elapsed):
        for number in sorted(ship.active):
            jet = JETS[number]
            mount = ship.world(jet.mount)
            direction = -rotate(V(jet.force).normalize(), ship.angle)
            normal = V(-direction.y, direction.x)
            length = 0.8 + ((int(elapsed * 120) * 13 + number * 53) % 11) * 0.065
            outer = (mount + normal * 0.19, mount + direction * length, mount - normal * 0.19)
            inner = (mount + normal * 0.08, mount + direction * (length * 0.62), mount - normal * 0.08)
            pg.draw.polygon(self.surface, (229, 122, 62), [self.screen(point) for point in outer])
            pg.draw.polygon(self.surface, (255, 231, 171), [self.screen(point) for point in inner])

    def ship(self, ship, elapsed):
        if not ship.alive:
            return
        color = COLORS[ship.side]
        self.exhaust(ship, elapsed)
        core = ship.world((0, 0))
        for key in ship.armor:
            if key != 'core':
                point = ship.world(MODULES[key].center)
                pg.draw.line(self.surface, blend(BG, color, 0.55), self.screen(core), self.screen(point),
                             max(1, round(self.zoom * 0.17)))
        for key, armor in ship.armor.items():
            spec = MODULES[key]
            self.hull(key, ship.world(spec.center), ship.angle, color, armor / spec.armor)
        center = self.screen(ship.position)
        if ship.side == 0:
            if ship.velocity.length_squared() > 0.04:
                arrow = ship.velocity * (self.zoom * 0.55)
                if arrow.length() > 124:
                    arrow.scale_to_length(124)
                tip = center + arrow
                wing = arrow.normalize() * 7
                vector_color = blend(BG, color, 0.55)
                pg.draw.line(self.surface, vector_color, center, tip, 1)
                for angle in (-32, 32):
                    pg.draw.line(self.surface, vector_color, tip, tip - wing.rotate(angle), 1)
            pg.draw.circle(self.surface, TEXT, pixels(center), 3, 1)
            if 'nose' in ship.armor:
                for distance in (3.25, 3.7, 4.15, 4.6):
                    pg.draw.circle(self.surface, blend(BG, color, 0.63), pixels(self.screen(ship.world((distance, 0)))), 1)
        offset = max(32, self.zoom * 2.35)
        self.text(ship.name.upper(), center - V(0, offset), color, anchor='midbottom')

    def field(self, match):
        self.surface.set_clip(ARENA)
        self.backdrop(match.elapsed)
        mode = 'FREE FIRE' if match.practice else 'DUEL'
        self.text(mode, (ARENA.x + 18, ARENA.y + 17), CYAN, self.mono)
        if not match.practice and match.elapsed < 2.8:
            self.text(f'Rival activates in {max(1, ceil(2.8 - match.elapsed))}',
                      (ARENA.x + 18, ARENA.y + 43), MUTED)
        for part in match.fragments:
            self.hull(part.key, part.position, part.angle, COLORS[part.side], 0.4, fragment=True)
        for ship in match.ships:
            self.ship(ship, match.elapsed)
        for shot in match.shots:
            end = self.screen(shot.position)
            streak = max(3.0, min(17.0, shot.velocity.length() * self.zoom * 0.013))
            direction = shot.velocity.normalize() if shot.velocity.length_squared() else V()
            pg.draw.line(self.surface, COLORS[shot.side], end, end - direction * streak, 2)
            pg.draw.circle(self.surface, TEXT, pixels(end), 2)
        for position, born, breakup in match.effects:
            age = match.elapsed - born
            duration = 0.65 if breakup else 0.17
            if age > duration:
                continue
            center = self.screen(position)
            progress = age / duration
            radius = max(2, round((0.15 + progress * (2.6 if breakup else 0.55)) * self.zoom))
            pg.draw.circle(self.surface, blend(ORANGE, BG, progress ** 0.65), pixels(center), radius,
                           2 if radius > 3 else 1)
        for index, (timestamp, side, key) in enumerate(match.events[-2:]):
            if match.elapsed - timestamp > 6:
                continue
            event = 'Core lost' if key == 'core' else f'{MODULES[key].title} detached'
            who = 'YOU' if side == 0 else match.enemy.name.upper()
            self.text(f'{who}  /  {event}', (ARENA.left + 19, ARENA.bottom - 85 + index * 22), COLORS[side])
        self.surface.set_clip(None)
        pg.draw.rect(self.surface, LINE, ARENA, 1)

    def instruments(self, match):
        ship = match.player
        self.box(SIDE)
        x = SIDE.left + 18
        self.text('YOUR SHIP', (x, 106), CYAN, self.mono)
        self.text('SPEED', (x, 140), MUTED)
        self.text('SPIN', (x + 143, 140), MUTED)
        self.text(f'{ship.velocity.length():.1f} m/s', (x, 158), TEXT, self.mono)
        self.text(f'{degrees(ship.spin):+.0f} deg/s', (x + 143, 158), TEXT, self.mono)
        self.text('MASS', (x, 192), MUTED)
        self.text('RANGE', (x + 143, 192), MUTED)
        self.text(f'{ship.mass:.0f} kg' if ship.alive else '—', (x, 210), TEXT, self.mono)
        live_pair = ship.alive and match.enemy.alive
        distance = ship.position.distance_to(match.enemy.position)
        self.text(f'{distance:.1f} m' if live_pair else '—', (x + 143, 210), TEXT, self.mono)
        pg.draw.line(self.surface, LINE, (x, 246), (SIDE.right - 18, 246))
        self.text('THRUSTERS', (x, 258), TEXT, self.mono)
        self.text('Toggle 1–8', (SIDE.right - 18, 259), MUTED, anchor='topright')
        labels = ('Port fwd', 'Stbd fwd', 'Port rev', 'Stbd rev', 'Nose right', 'Nose left', 'Tail right', 'Tail left')
        for number, label in enumerate(labels, 1):
            col = (number - 1) % 2
            row = (number - 1) // 2
            rect = pg.Rect(x + col * 146, 283 + row * 35, 136, 30)
            attached = ship.available(number)
            firing = number in ship.active
            tone = ORANGE if firing else (MUTED if attached else RED)
            self.box(rect, (46, 35, 26) if firing else (12, 19, 30), tone if firing else LINE, 5)
            self.text(str(number), (rect.left + 8, rect.centery), tone, self.mono, anchor='midleft')
            self.text(label if attached else 'Lost', (rect.left + 31, rect.centery), tone, anchor='midleft')

        pg.draw.line(self.surface, LINE, (x, 437), (SIDE.right - 18, 437))
        self.text('MODULE ARMOR', (x, 449), TEXT, self.mono)
        self.text('YOU', (SIDE.right - 82, 451), CYAN, anchor='topright')
        self.text('RIVAL' if not match.practice else 'TARGET', (SIDE.right - 18, 451), RED, anchor='topright')
        names = ('Core', 'Port booster', 'Stbd booster', 'Nose + cannon', 'Tail')
        for index, (key, name) in enumerate(zip(MODULES, names)):
            y = 480 + index * 26
            self.text(name, (x, y), MUTED if key in ship.armor else RED)
            for side, hull in enumerate(match.ships):
                hp = hull.armor.get(key, 0)
                spec = MODULES[key]
                start = SIDE.right - 124 + side * 64
                for segment in range(spec.armor):
                    cell = pg.Rect(start + segment * 5, y + 4, 4, 9)
                    pg.draw.rect(self.surface, COLORS[side] if segment < hp else (40, 53, 72), cell)
        gun = 'CANNON LOST' if 'nose' not in ship.armor else ('CYCLING' if ship.cooldown > 0 else 'CANNON READY')
        self.text(gun, (x, 628), CYAN if gun == 'CANNON READY' else ORANGE, self.mono)
        self.text('SPACE', (SIDE.right - 18, 629), MUTED, anchor='topright')

    def footer(self):
        self.box(pg.Rect(34, 694, 1212, 72))
        self.text('INTACT SHIP', (52, 710), MUTED)
        self.text('1+2  Forward     3+4  Reverse     5+8  Turn CW     6+7  Turn CCW', (181, 708), TEXT, self.mono)
        self.text('X  Close all jets     R  Restart     H  Flight manual     Esc  Pause', (181, 736), MUTED, self.mono)

    def modal(self, headline, lines, action, detail, color=CYAN):
        veil = pg.Surface(ARENA.size, pg.SRCALPHA)
        veil.fill((4, 9, 16, 174))
        self.surface.blit(veil, ARENA.topleft)
        rect = pg.Rect(ARENA.centerx - 313, ARENA.centery - 170, 626, 340)
        self.box(rect, (15, 25, 39), blend(LINE, color, 0.5), 12)
        x = rect.left + 35
        self.text(headline, (x, rect.top + 31), TEXT, self.large)
        for index, line in enumerate(lines):
            self.text(line, (x, rect.top + 105 + index * 32), MUTED, self.body)
        self.text(action, (x, rect.bottom - 76), color, self.mono)
        self.text(detail, (x, rect.bottom - 48), MUTED)

    def frame(self, match, overlay):
        self.surface.fill(BG)
        self.text('VECTOR FAULT', (34, 24), TEXT, self.title)
        self.text('Duel  /  F1     Free fire  /  F2', (1246, 37), MUTED, self.mono, anchor='topright')
        self.field(match)
        self.instruments(match)
        self.footer()
        if overlay in ('intro', 'help'):
            self.modal('Manual flight', (
                'Tap 1–8 to latch individual thrusters on or off.',
                'Counter-thrust to stop drifting or spinning.',
                'Hold Space to fire. A direct hit can strip away your controls.',
            ), 'D  Start duel       B  Start free fire',
                'ENTER  Start duel' if overlay == 'intro' else 'H or ENTER  Return to flight')
        elif overlay == 'pause':
            self.modal('Flight paused', ('Thrusters retain their current switch positions.',),
                       'ESC or ENTER  Resume', 'R  Restart this scenario')
        elif not match.player.alive or not match.enemy.alive:
            if not match.player.alive and not match.enemy.alive:
                title, color = 'Both cores lost', ORANGE
            elif not match.player.alive:
                title, color = 'Core lost', RED
            else:
                title, color = ('Target destroyed' if match.practice else 'Duel won'), CYAN
            self.modal(title, (f'Elapsed time  {match.finished_at:.1f} seconds',
                               f'Separated modules  {len(match.fragments)}'),
                       'R  Fly again', 'F1  Duel     F2  Free fire', color)
        return self.surface


KEYS = {pg.K_1 + index: index + 1 for index in range(8)}
KEYS.update({getattr(pg, f'K_KP{number}'): number for number in range(1, 9)})


class Game:
    def __init__(self):
        self.match = Match()
        self.overlay = 'intro'
        self.accumulator = 0.0
        self.running = True

    def reset(self, practice):
        self.match = Match(practice)
        self.overlay = None
        self.accumulator = 0.0

    def handle(self, event):
        if event.type == pg.QUIT:
            self.running = False
        elif event.type == pg.WINDOWFOCUSLOST and self.overlay is None:
            self.overlay = 'pause'
            self.match.fire_order = False
        elif event.type == pg.KEYDOWN:
            key = event.key
            if key in (pg.K_F1, pg.K_d) or (key == pg.K_RETURN and self.overlay == 'intro'):
                self.reset(False)
            elif key in (pg.K_F2, pg.K_b):
                self.reset(True)
            elif key == pg.K_r and self.overlay != 'intro':
                self.reset(self.match.practice)
            elif key == pg.K_h:
                if self.overlay != 'intro':
                    self.overlay = None if self.overlay == 'help' else 'help'
            elif key == pg.K_ESCAPE:
                if self.overlay == 'intro':
                    self.running = False
                else:
                    self.overlay = 'pause' if self.overlay is None else None
            elif key == pg.K_RETURN and self.overlay in ('pause', 'help'):
                self.overlay = None
            elif key == pg.K_x:
                self.match.player.active.clear()
            elif key in KEYS and self.overlay is None and self.match.finished_at is None:
                self.match.player.toggle(KEYS[key])

    def tick(self, dt, fire):
        if self.overlay is not None:
            return
        match = self.match
        match.fire_order = fire and match.player.alive and match.enemy.alive
        self.accumulator += min(dt, 0.1)
        while self.accumulator >= STEP:
            self.accumulator -= STEP
            match.step()


def main():
    pg.init()
    window = pg.display.set_mode(SIZE, pg.RESIZABLE)
    pg.display.set_caption('Vector Fault')
    display = Display()
    game = Game()
    clock = pg.time.Clock()
    while game.running:
        dt = clock.tick(60) / 1000
        previous_match = game.match
        for event in pg.event.get():
            game.handle(event)
        game.tick(dt, pg.key.get_pressed()[pg.K_SPACE])
        display.update_camera(game.match, dt if game.match is previous_match else 1.0)
        image = display.frame(game.match, game.overlay)
        width, height = window.get_size()
        scale = min(width / SIZE[0], height / SIZE[1])
        fitted = (max(1, round(scale * SIZE[0])), max(1, round(scale * SIZE[1])))
        if fitted != SIZE:
            image = pg.transform.smoothscale(image, fitted)
        window.fill(BG)
        window.blit(image, ((width - fitted[0]) // 2, (height - fitted[1]) // 2))
        pg.display.flip()
    pg.quit()


if __name__ == '__main__':
    main()
