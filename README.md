# Vector Fault

[click link play](https://lukesamuel2607-cmyk.github.io/ship-fiting-thing-v1/)

Browser controls: **B** for free fire and **D** for a duel. Click the game once to start.

Vector Fault is a 2D spacecraft combat game about flying a damaged vehicle by hand. Each number key controls a single thruster. Losing a booster takes two controls offline and changes the way every remaining thruster turns the ship.

![Free-fire mode showing a port booster separating from the target](flight.png)

## Run it

From this folder, with Python 3.12 installed, run the following in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe game.py
```

On macOS or Linux, create the environment with `python3 -m venv .venv` and use `.venv/bin/python` in the last two commands.

## Fly it

| Key | Action |
| --- | --- |
| `F1` | Duel an autopilot flying under the same physics and damage rules |
| `F2` | Free fire against a passive ship, starting with its port booster in your sights |
| `1`–`8` | Toggle individual thrusters. Tap a key again to close that jet. |
| `Space` | Fire the pulse cannon. Hold for repeat shots. |
| `X` | Close all jets |
| `R` | Restart the current scenario |
| `H` / `Esc` | Show the flight manual / pause |

With an intact ship, `1` + `2` accelerates forward, and `3` + `4` accelerates backward. `5` + `8` adds clockwise spin, and `6` + `7` adds counterclockwise spin. Switch off a turn pair and pulse the opposite pair to arrest the rotation. Use the speed and spin readouts to judge when to cut thrust. The small ring on your ship marks its current center of mass. The cyan line shows its velocity direction.

In free fire, hold `Space` for about one second to break off the target’s first booster. The target has its own armor readout, and the detached part can still intercept a shot. In a duel, destroying the core ends the match. A detached nose takes the cannon with it.

## Simulation

- The physics step runs at 120 Hz using metres, kilograms, seconds, and radians. Each active jet applies a body-frame force and a torque from its lever arm about the current center of mass. Inertial motion continues after cutoff.
- On separation, each module inherits the parent’s angular velocity and the linear velocity at its own center. The remaining hull recomputes its mass, center of mass, and moment of inertia using the parallel-axis theorem. Tests check conservation of linear and angular momentum at separation.
- The fictional pulse cannon has recoil and fires projectiles with finite travel time. A projectile inherits the muzzle’s velocity. Swept segment tests against moving modules catch hits that a check at the end of each frame would miss. Detached modules participate in collision and impact calculations.
- The rival uses feedback to propose a force and torque, then searches the available on/off thruster combinations. Damage shrinks the set of commands it can use without giving it a separate flight model.

The model approximates short-range motion in a local 2D plane. It uses circular collision shapes and disc moments of inertia. Armor and pulse damage are game rules, and the simulation treats propellant mass as constant. Orbital gravity and out-of-plane tumbling are outside this model.

`physics.py` contains the simulation and rival pilot. `game.py` handles the keyboard, display, and match interface. Run the physics tests with `python -m unittest -v` from the activated environment.
