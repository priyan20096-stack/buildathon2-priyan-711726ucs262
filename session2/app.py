"""
ZOMBIE SHOOTER (top-down) - Pygame project
------------------------------------------
Survive endless waves of zombies. Aim with the mouse, shoot, reload,
and grab pick-ups dropped by dead zombies.

Controls:
    W A S D / Arrow keys ... move
    Mouse .................. aim
    Left mouse button ...... shoot (hold for auto-fire)
    R ...................... reload
    P ...................... pause
    ENTER .................. start / restart
    ESC .................... quit

Zombies:  walker (normal), runner (fast, weak), brute (slow, tanky, hits hard)
Pick-ups: green + = medkit, orange S = shotgun (10 s), yellow R = rapid fire (10 s)

Run with:  python zombie_shooter.py
"""
import math
import os
import random
import sys

import pygame
from pygame.math import Vector2

# ----------------------------------------------------------------- settings
WIDTH, HEIGHT = 1000, 700
FPS = 60
HS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zombie_highscore.txt")

MAG_SIZE = 12
RELOAD_MS = 1200
PLAYER_RADIUS = 16
PLAYER_SPEED = 4.0

BG = (28, 34, 28)
GRID = (36, 44, 36)
WHITE = (255, 255, 255)
RED = (220, 50, 50)
GREEN = (80, 220, 110)
YELLOW = (255, 220, 70)
ORANGE = (255, 150, 50)
GREY = (160, 165, 175)
BLUE = (90, 150, 230)
DARK = (12, 14, 12)

ZOMBIE_KINDS = {
    "walker": dict(hp=2, speed=1.3, radius=16, dmg=10, points=10, color=(90, 160, 90)),
    "runner": dict(hp=1, speed=2.7, radius=13, dmg=8, points=15, color=(160, 195, 70)),
    "brute": dict(hp=9, speed=0.9, radius=26, dmg=25, points=40, color=(70, 115, 85)),
}


# ----------------------------------------------------------------- helpers
def load_high_score():
    try:
        with open(HS_FILE, "r") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def save_high_score(score):
    try:
        with open(HS_FILE, "w") as f:
            f.write(str(score))
    except OSError:
        pass


def draw_text(surface, text, font, color, center=None, topleft=None, topright=None):
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center:
        rect.center = center
    elif topleft:
        rect.topleft = topleft
    elif topright:
        rect.topright = topright
    surface.blit(img, rect)


# ----------------------------------------------------------------- classes
class Particle:
    def __init__(self, pos, color, speed=(1, 4), life=(15, 30), size=3):
        angle = random.uniform(0, math.tau)
        spd = random.uniform(*speed)
        self.pos = Vector2(pos)
        self.vel = Vector2(math.cos(angle), math.sin(angle)) * spd
        self.life = random.randint(*life)
        self.max_life = self.life
        self.color = color
        self.size = size

    def update(self):
        self.pos += self.vel
        self.vel *= 0.93
        self.life -= 1

    def draw(self, surf):
        k = max(self.life, 0) / self.max_life
        color = tuple(int(c * k) for c in self.color)
        pygame.draw.circle(surf, color, (int(self.pos.x), int(self.pos.y)), max(1, int(self.size * k)))


class Bullet:
    def __init__(self, pos, angle, speed, life):
        self.pos = Vector2(pos)
        self.vel = Vector2(math.cos(angle), math.sin(angle)) * speed
        self.life = life
        self.dead = False

    def update(self):
        self.pos += self.vel
        self.life -= 1
        if (self.life <= 0 or self.pos.x < -20 or self.pos.x > WIDTH + 20
                or self.pos.y < -20 or self.pos.y > HEIGHT + 20):
            self.dead = True

    def draw(self, surf):
        tail = self.pos - self.vel * 0.9
        pygame.draw.line(surf, YELLOW, tail, self.pos, 3)


class Zombie:
    def __init__(self, kind, wave):
        spec = ZOMBIE_KINDS[kind]
        self.kind = kind
        self.radius = spec["radius"]
        self.damage = spec["dmg"]
        self.points = spec["points"]
        self.color = spec["color"]
        self.hp = spec["hp"] + (wave // 4 if kind != "runner" else 0)
        self.speed = spec["speed"] * (1 + min(wave, 15) * 0.02)
        self.attack_ready = 0
        self.hit_flash = 0
        self.dir = Vector2(0, 1)
        # spawn just outside a random edge of the screen
        side = random.randint(0, 3)
        m = 40
        if side == 0:
            self.pos = Vector2(random.randint(0, WIDTH), -m)
        elif side == 1:
            self.pos = Vector2(random.randint(0, WIDTH), HEIGHT + m)
        elif side == 2:
            self.pos = Vector2(-m, random.randint(0, HEIGHT))
        else:
            self.pos = Vector2(WIDTH + m, random.randint(0, HEIGHT))

    def update(self, target):
        d = target - self.pos
        if d.length_squared() > 1:
            self.dir = d.normalize()
            self.pos += self.dir * self.speed
        if self.hit_flash > 0:
            self.hit_flash -= 1

    def draw(self, surf):
        r = self.radius
        color = WHITE if self.hit_flash > 0 else self.color
        perp = Vector2(-self.dir.y, self.dir.x)
        # arms stretched towards the player
        for side in (-1, 1):
            arm = self.pos + self.dir * r * 0.95 + perp * side * r * 0.75
            pygame.draw.circle(surf, color, (int(arm.x), int(arm.y)), max(3, int(r * 0.32)))
        pygame.draw.circle(surf, color, (int(self.pos.x), int(self.pos.y)), r)
        pygame.draw.circle(surf, DARK, (int(self.pos.x), int(self.pos.y)), r, 2)
        for side in (-1, 1):
            eye = self.pos + self.dir * r * 0.45 + perp * side * r * 0.35
            pygame.draw.circle(surf, RED, (int(eye.x), int(eye.y)), max(2, int(r * 0.17)))


class Pickup:
    KINDS = {"medkit": (GREEN, "+"), "shotgun": (ORANGE, "S"), "rapid": (YELLOW, "R")}

    def __init__(self, pos, kind, born, font):
        self.pos = Vector2(pos)
        self.kind = kind
        self.born = born
        self.dead = False
        self.color, label = self.KINDS[kind]
        self.label = font.render(label, True, DARK)

    def draw(self, surf, now):
        age = now - self.born
        if age > 8000 and (now // 150) % 2 == 0:   # blink before disappearing
            return
        c = (int(self.pos.x), int(self.pos.y))
        pygame.draw.circle(surf, self.color, c, 14)
        pygame.draw.circle(surf, WHITE, c, 14, 2)
        surf.blit(self.label, self.label.get_rect(center=c))


class Player:
    def __init__(self):
        self.pos = Vector2(WIDTH / 2, HEIGHT / 2)
        self.radius = PLAYER_RADIUS
        self.hp = 100
        self.ammo = MAG_SIZE
        self.next_shot = 0
        self.reload_until = 0
        self.shotgun_until = 0
        self.rapid_until = 0
        self.flash_until = 0
        self.angle = 0.0

    def update(self, keys, mouse_pos):
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        move = Vector2(dx, dy)
        if move.length_squared() > 0:
            self.pos += move.normalize() * PLAYER_SPEED
        self.pos.x = max(self.radius, min(WIDTH - self.radius, self.pos.x))
        self.pos.y = max(self.radius, min(HEIGHT - self.radius, self.pos.y))
        aim = Vector2(mouse_pos) - self.pos
        self.angle = math.atan2(aim.y, aim.x)

    @property
    def muzzle(self):
        return self.pos + Vector2(math.cos(self.angle), math.sin(self.angle)) * (self.radius + 20)

    def draw(self, surf, now):
        d = Vector2(math.cos(self.angle), math.sin(self.angle))
        tip = self.pos + d * (self.radius + 18)
        pygame.draw.line(surf, (50, 50, 55), self.pos + d * 6, tip, 7)          # gun
        pygame.draw.circle(surf, BLUE, (int(self.pos.x), int(self.pos.y)), self.radius)
        pygame.draw.circle(surf, WHITE, (int(self.pos.x), int(self.pos.y)), self.radius, 2)
        head = self.pos + d * 4
        pygame.draw.circle(surf, (230, 200, 160), (int(head.x), int(head.y)), 7)
        if now < self.flash_until:                                              # muzzle flash
            m = self.muzzle
            pygame.draw.circle(surf, YELLOW, (int(m.x), int(m.y)), 9)
            pygame.draw.circle(surf, WHITE, (int(m.x), int(m.y)), 4)


# ----------------------------------------------------------------- game
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Zombie Shooter")
        self.clock = pygame.time.Clock()
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.decals = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.hurt_overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.hurt_overlay.fill((200, 0, 0, 70))
        self.font_big = pygame.font.SysFont("arial", 68, bold=True)
        self.font = pygame.font.SysFont("arial", 28)
        self.font_small = pygame.font.SysFont("arial", 20, bold=True)
        self.high_score = load_high_score()
        self.state = "menu"      # menu | play | pause | over
        self.reset()

    def reset(self):
        self.time = 0            # game time in ms (does not advance while paused)
        self.player = Player()
        self.bullets = []
        self.zombies = []
        self.pickups = []
        self.particles = []
        self.decals.fill((0, 0, 0, 0))
        self.score = 0
        self.kills = 0
        self.wave = 0
        self.to_spawn = 0
        self.next_spawn = 0
        self.spawn_interval = 1000
        self.break_until = 1500          # short pause before wave 1
        self.in_break = True
        self.banner_until = 0
        self.hurt_until = 0
        self.shake = 0
        self.new_high = False

    # ---------------------------------------------------------- events
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit()
                if self.state in ("menu", "over") and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.reset()
                    self.state = "play"
                elif self.state == "play":
                    if event.key == pygame.K_p:
                        self.state = "pause"
                    elif event.key == pygame.K_r:
                        self.start_reload()
                elif self.state == "pause" and event.key == pygame.K_p:
                    self.state = "play"

    def quit(self):
        pygame.quit()
        sys.exit()

    # ---------------------------------------------------------- weapons
    def start_reload(self):
        p = self.player
        if p.ammo < MAG_SIZE and self.time >= p.reload_until:
            p.reload_until = self.time + RELOAD_MS

    def try_shoot(self):
        p = self.player
        t = self.time
        if t < p.next_shot or t < p.reload_until:
            return
        if t < p.shotgun_until:
            for _ in range(7):
                p.next_shot = t + 650
                self.bullets.append(Bullet(p.muzzle, p.angle + random.uniform(-0.28, 0.28),
                                           random.uniform(11, 15), 28))
            self.shake = max(self.shake, 5)
        elif t < p.rapid_until:
            p.next_shot = t + 90
            self.bullets.append(Bullet(p.muzzle, p.angle + random.uniform(-0.08, 0.08), 15, 55))
            self.shake = max(self.shake, 2)
        else:
            if p.ammo <= 0:
                self.start_reload()
                return
            p.ammo -= 1
            p.next_shot = t + 250
            self.bullets.append(Bullet(p.muzzle, p.angle + random.uniform(-0.02, 0.02), 15, 55))
            self.shake = max(self.shake, 2)
            if p.ammo == 0:
                self.start_reload()
        p.flash_until = t + 60

    # ---------------------------------------------------------- waves
    def start_wave(self):
        self.wave += 1
        self.to_spawn = 5 + self.wave * 3
        self.spawn_interval = max(350, 1200 - self.wave * 70)
        self.next_spawn = self.time
        self.in_break = False
        self.banner_until = self.time + 1800

    def spawn_zombie(self):
        roll = random.random()
        if self.wave >= 3 and roll < 0.12:
            kind = "brute"
        elif self.wave >= 2 and roll < 0.38:
            kind = "runner"
        else:
            kind = "walker"
        self.zombies.append(Zombie(kind, self.wave))
        self.to_spawn -= 1

    def kill_zombie(self, z):
        self.score += z.points
        self.kills += 1
        for _ in range(14):
            self.particles.append(Particle(z.pos, (150, 20, 20), (1, 5), (15, 35), 4))
        # permanent blood splat on the floor
        for _ in range(5):
            off = Vector2(random.uniform(-z.radius, z.radius), random.uniform(-z.radius, z.radius))
            pygame.draw.circle(self.decals, (90, 10, 10, 150), (int(z.pos.x + off.x), int(z.pos.y + off.y)),
                               random.randint(3, int(z.radius * 0.7) + 3))
        if random.random() < 0.15:
            kind = random.choice(["medkit", "shotgun", "rapid", "medkit"])
            self.pickups.append(Pickup(z.pos, kind, self.time, self.font_small))

    # ---------------------------------------------------------- update
    def damage_player(self, amount):
        p = self.player
        p.hp -= amount
        self.hurt_until = self.time + 200
        self.shake = max(self.shake, 8)
        for _ in range(6):
            self.particles.append(Particle(p.pos, (180, 30, 30), (1, 4), (10, 20), 3))
        if p.hp <= 0:
            p.hp = 0
            self.state = "over"
            for _ in range(40):
                self.particles.append(Particle(p.pos, (200, 40, 40), (1, 7), (20, 45), 5))
            if self.score > self.high_score:
                self.high_score = self.score
                self.new_high = True
                save_high_score(self.score)

    def update_play(self, dt):
        self.time += dt
        t = self.time
        p = self.player
        keys = pygame.key.get_pressed()
        mouse = pygame.mouse.get_pos()

        p.update(keys, mouse)
        if pygame.mouse.get_pressed()[0]:
            self.try_shoot()

        # reload finished?
        if p.reload_until and t >= p.reload_until:
            p.ammo = MAG_SIZE
            p.reload_until = 0

        # wave logic
        if self.in_break:
            if t >= self.break_until:
                self.start_wave()
        else:
            if self.to_spawn > 0 and t >= self.next_spawn:
                self.spawn_zombie()
                self.next_spawn = t + self.spawn_interval
            elif self.to_spawn == 0 and not self.zombies:
                self.in_break = True
                self.break_until = t + 3000
                self.banner_until = t + 3000

        # movement
        for b in self.bullets:
            b.update()
        for z in self.zombies:
            z.update(p.pos)
        for part in self.particles:
            part.update()

        # zombies push each other apart so they don't stack into one blob
        n = len(self.zombies)
        for i in range(n):
            a = self.zombies[i]
            for j in range(i + 1, n):
                b = self.zombies[j]
                d = a.pos - b.pos
                dist = d.length()
                min_dist = a.radius + b.radius
                if 0 < dist < min_dist:
                    push = d.normalize() * (min_dist - dist) * 0.5
                    a.pos += push
                    b.pos -= push

        # bullets -> zombies
        for b in self.bullets:
            for z in self.zombies:
                if z.hp > 0 and (b.pos - z.pos).length() < z.radius + 3:
                    z.hp -= 1
                    z.hit_flash = 4
                    if b.vel.length_squared() > 0:
                        z.pos += b.vel.normalize() * 3        # small knockback
                    b.dead = True
                    for _ in range(3):
                        self.particles.append(Particle(b.pos, (150, 20, 20), (1, 3), (8, 16), 3))
                    if z.hp <= 0:
                        self.kill_zombie(z)
                    break

        # zombies -> player
        for z in self.zombies:
            if z.hp > 0 and (z.pos - p.pos).length() < z.radius + p.radius and t >= z.attack_ready:
                z.attack_ready = t + 700
                self.damage_player(z.damage)

        # pickups -> player
        for pu in self.pickups:
            if (pu.pos - p.pos).length() < 24 + 14:
                pu.dead = True
                if pu.kind == "medkit":
                    p.hp = min(100, p.hp + 35)
                elif pu.kind == "shotgun":
                    p.shotgun_until = t + 10000
                else:
                    p.rapid_until = t + 10000
            elif t - pu.born > 10000:
                pu.dead = True

        # clean up
        self.bullets = [b for b in self.bullets if not b.dead]
        self.zombies = [z for z in self.zombies if z.hp > 0]
        self.pickups = [x for x in self.pickups if not x.dead]
        self.particles = [x for x in self.particles if x.life > 0]

    def update(self, dt):
        if self.state == "play":
            self.update_play(dt)
        elif self.state == "over":
            for part in self.particles:
                part.update()
            self.particles = [x for x in self.particles if x.life > 0]
        if self.shake > 0:
            self.shake -= 1

    # ---------------------------------------------------------- drawing
    def draw_background(self):
        self.canvas.fill(BG)
        for x in range(0, WIDTH, 50):
            pygame.draw.line(self.canvas, GRID, (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, 50):
            pygame.draw.line(self.canvas, GRID, (0, y), (WIDTH, y))
        self.canvas.blit(self.decals, (0, 0))

    def draw_crosshair(self):
        mx, my = pygame.mouse.get_pos()
        pygame.draw.circle(self.canvas, WHITE, (mx, my), 12, 1)
        for dx, dy in ((-18, 0), (18, 0), (0, -18), (0, 18)):
            pygame.draw.line(self.canvas, WHITE, (mx + dx // 2, my + dy // 2), (mx + dx, my + dy), 2)

    def draw_hud(self):
        p = self.player
        t = self.time
        # health bar
        pygame.draw.rect(self.canvas, (60, 20, 20), (20, 20, 240, 22), border_radius=4)
        w = int(240 * p.hp / 100)
        if w > 0:
            pygame.draw.rect(self.canvas, GREEN if p.hp > 35 else RED, (20, 20, w, 22), border_radius=4)
        pygame.draw.rect(self.canvas, WHITE, (20, 20, 240, 22), 2, border_radius=4)
        draw_text(self.canvas, f"HP {p.hp}", self.font_small, WHITE, center=(140, 31))

        # weapon / ammo
        if t < p.shotgun_until:
            weapon = f"SHOTGUN  {(p.shotgun_until - t) // 1000 + 1}s"
            color = ORANGE
        elif t < p.rapid_until:
            weapon = f"RAPID FIRE  {(p.rapid_until - t) // 1000 + 1}s"
            color = YELLOW
        elif t < p.reload_until:
            weapon = "RELOADING..."
            color = RED
        else:
            weapon = f"AMMO {p.ammo}/{MAG_SIZE}"
            color = WHITE
        draw_text(self.canvas, weapon, self.font, color, topleft=(20, 52))

        draw_text(self.canvas, f"Score: {self.score}", self.font, WHITE, topright=(WIDTH - 20, 15))
        draw_text(self.canvas, f"Best: {self.high_score}", self.font_small, GREY, topright=(WIDTH - 20, 50))
        draw_text(self.canvas, f"Wave {self.wave}   Kills {self.kills}", self.font_small, GREY,
                  topright=(WIDTH - 20, 76))

        if t < self.banner_until:
            if self.in_break:
                draw_text(self.canvas, f"WAVE {self.wave + 1} INCOMING", self.font_big, YELLOW,
                          center=(WIDTH // 2, HEIGHT // 3))
            else:
                draw_text(self.canvas, f"WAVE {self.wave}", self.font_big, RED,
                          center=(WIDTH // 2, HEIGHT // 3))

    def draw(self):
        now = self.time
        self.draw_background()

        if self.state == "menu":
            draw_text(self.canvas, "ZOMBIE SHOOTER", self.font_big, RED, center=(WIDTH // 2, 170))
            draw_text(self.canvas, "Press ENTER to start", self.font, WHITE, center=(WIDTH // 2, 270))
            lines = ["Move: WASD / Arrows        Aim: Mouse",
                     "Shoot: Left click (hold)   Reload: R",
                     "Pause: P                   Quit: ESC",
                     "Pick-ups:  + medkit   S shotgun   R rapid fire"]
            for i, line in enumerate(lines):
                draw_text(self.canvas, line, self.font_small, GREY, center=(WIDTH // 2, 350 + i * 32))
            draw_text(self.canvas, f"High score: {self.high_score}", self.font, YELLOW,
                      center=(WIDTH // 2, 540))
        else:
            for pu in self.pickups:
                pu.draw(self.canvas, now)
            for z in self.zombies:
                z.draw(self.canvas)
            for b in self.bullets:
                b.draw(self.canvas)
            if self.state != "over":
                self.player.draw(self.canvas, now)
            for part in self.particles:
                part.draw(self.canvas)
            if now < self.hurt_until:
                self.canvas.blit(self.hurt_overlay, (0, 0))
            self.draw_hud()

            if self.state == "pause":
                draw_text(self.canvas, "PAUSED", self.font_big, WHITE, center=(WIDTH // 2, HEIGHT // 2))
                draw_text(self.canvas, "Press P to resume", self.font, GREY,
                          center=(WIDTH // 2, HEIGHT // 2 + 60))
            elif self.state == "over":
                draw_text(self.canvas, "YOU DIED", self.font_big, RED, center=(WIDTH // 2, 250))
                draw_text(self.canvas, f"Score: {self.score}    Wave: {self.wave}    Kills: {self.kills}",
                          self.font, WHITE, center=(WIDTH // 2, 330))
                if self.new_high:
                    draw_text(self.canvas, "NEW HIGH SCORE!", self.font, YELLOW, center=(WIDTH // 2, 375))
                draw_text(self.canvas, "Press ENTER to try again", self.font, GREY,
                          center=(WIDTH // 2, 440))

        if self.state == "play":
            self.draw_crosshair()
        pygame.mouse.set_visible(self.state != "play")

        ox = random.randint(-self.shake, self.shake) if self.shake else 0
        oy = random.randint(-self.shake, self.shake) if self.shake else 0
        self.screen.fill((0, 0, 0))
        self.screen.blit(self.canvas, (ox, oy))
        pygame.display.flip()

    # ---------------------------------------------------------- main loop
    def run(self):
        while True:
            dt = self.clock.tick(FPS)
            self.handle_events()
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()