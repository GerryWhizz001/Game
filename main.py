import json
import math
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pygame


TITLE = "RogueLite Showcase"
WIDTH, HEIGHT = 960, 720
TILE = 24
MAP_W, MAP_H = 60, 40
FPS = 60
SAVE_PATH = "savegame.json"
LEADERBOARD_PATH = "leaderboard.json"


COLORS = {
    "bg": (18, 20, 24),
    "floor": (44, 48, 56),
    "wall": (18, 22, 28),
    "player": (82, 210, 162),
    "enemy": (220, 90, 90),
    "item": (210, 180, 90),
    "ui": (220, 220, 220),
    "ui_dim": (160, 160, 160),
    "rare": (95, 170, 255),
    "epic": (190, 115, 255),
    "legendary": (255, 200, 110),
    "poison": (120, 220, 120),
}


RARITY_TABLE = [
    ("common", 0.70),
    ("rare", 0.20),
    ("epic", 0.08),
    ("legendary", 0.02),
]


@dataclass
class Item:
    name: str
    rarity: str
    power: int
    kind: str


@dataclass
class StatusEffect:
    name: str
    turns: int
    power: int


@dataclass
class Entity:
    x: int
    y: int
    hp: int
    attack: int
    defense: int
    kind: str
    alive: bool = True
    status: List[StatusEffect] = field(default_factory=list)

    def apply_status(self):
        remaining = []
        for s in self.status:
            if s.name == "poison":
                self.hp -= s.power
            s.turns -= 1
            if s.turns > 0:
                remaining.append(s)
        self.status = remaining
        if self.hp <= 0:
            self.alive = False


def weighted_choice(table):
    r = random.random()
    acc = 0.0
    for name, weight in table:
        acc += weight
        if r <= acc:
            return name
    return table[-1][0]


def clamp(n, a, b):
    return max(a, min(b, n))


class Dungeon:
    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.tiles = [[1 for _ in range(h)] for _ in range(w)]
        self.rooms: List[pygame.Rect] = []

    def carve_room(self, rect: pygame.Rect):
        for x in range(rect.left, rect.right):
            for y in range(rect.top, rect.bottom):
                if 0 <= x < self.w and 0 <= y < self.h:
                    self.tiles[x][y] = 0

    def carve_corridor(self, x1, y1, x2, y2):
        if random.random() < 0.5:
            self.carve_h_corridor(x1, x2, y1)
            self.carve_v_corridor(y1, y2, x2)
        else:
            self.carve_v_corridor(y1, y2, x1)
            self.carve_h_corridor(x1, x2, y2)

    def carve_h_corridor(self, x1, x2, y):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            if 0 <= x < self.w and 0 <= y < self.h:
                self.tiles[x][y] = 0

    def carve_v_corridor(self, y1, y2, x):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            if 0 <= x < self.w and 0 <= y < self.h:
                self.tiles[x][y] = 0

    def generate(self, room_attempts=60):
        self.tiles = [[1 for _ in range(self.h)] for _ in range(self.w)]
        self.rooms = []
        for _ in range(room_attempts):
            w = random.randint(4, 9)
            h = random.randint(4, 9)
            x = random.randint(1, self.w - w - 2)
            y = random.randint(1, self.h - h - 2)
            new_room = pygame.Rect(x, y, w, h)
            if any(new_room.colliderect(r.inflate(2, 2)) for r in self.rooms):
                continue
            self.carve_room(new_room)
            if self.rooms:
                prev = self.rooms[-1].center
                cur = new_room.center
                self.carve_corridor(prev[0], prev[1], cur[0], cur[1])
            self.rooms.append(new_room)


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Consolas", 16)
        self.big_font = pygame.font.SysFont("Consolas", 22, bold=True)
        self.reset()

    def reset(self):
        self.dungeon = Dungeon(MAP_W, MAP_H)
        self.dungeon.generate()
        start_room = random.choice(self.dungeon.rooms)
        self.player = Entity(start_room.centerx, start_room.centery, 30, 6, 2, "player")
        self.enemies: List[Entity] = []
        self.items: Dict[Tuple[int, int], Item] = {}
        self.score = 0
        self.turn = 0
        self.message = "Explore, loot, survive."
        self.spawn_entities()
        self.spawn_items()

    def spawn_entities(self, count=12):
        self.enemies = []
        for _ in range(count):
            room = random.choice(self.dungeon.rooms)
            x = random.randint(room.left + 1, room.right - 2)
            y = random.randint(room.top + 1, room.bottom - 2)
            if (x, y) == (self.player.x, self.player.y):
                continue
            enemy = Entity(x, y, 10, 4, 1, "enemy")
            self.enemies.append(enemy)

    def spawn_items(self, count=20):
        self.items = {}
        for _ in range(count):
            room = random.choice(self.dungeon.rooms)
            x = random.randint(room.left + 1, room.right - 2)
            y = random.randint(room.top + 1, room.bottom - 2)
            if self.dungeon.tiles[x][y] == 1:
                continue
            rarity = weighted_choice(RARITY_TABLE)
            power = {"common": 1, "rare": 2, "epic": 4, "legendary": 6}[rarity]
            name = f"{rarity.capitalize()} Relic"
            kind = random.choice(["attack", "defense", "heal"])
            self.items[(x, y)] = Item(name, rarity, power, kind)

    def save(self):
        data = {
            "player": self.entity_to_dict(self.player),
            "enemies": [self.entity_to_dict(e) for e in self.enemies if e.alive],
            "items": [
                {"x": k[0], "y": k[1], **vars(v)} for k, v in self.items.items()
            ],
            "tiles": self.dungeon.tiles,
            "score": self.score,
            "turn": self.turn,
        }
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        self.message = "Game saved."

    def load(self):
        if not os.path.exists(SAVE_PATH):
            self.message = "No save found."
            return
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.dungeon = Dungeon(MAP_W, MAP_H)
        self.dungeon.tiles = data["tiles"]
        self.player = self.dict_to_entity(data["player"])
        self.enemies = [self.dict_to_entity(e) for e in data["enemies"]]
        self.items = {}
        for it in data["items"]:
            self.items[(it["x"], it["y"])] = Item(
                it["name"], it["rarity"], it["power"], it["kind"]
            )
        self.score = data["score"]
        self.turn = data["turn"]
        self.message = "Game loaded."

    def update_leaderboard(self):
        board = []
        if os.path.exists(LEADERBOARD_PATH):
            with open(LEADERBOARD_PATH, "r", encoding="utf-8") as f:
                board = json.load(f)
        board.append({"score": self.score, "turn": self.turn})
        board = sorted(board, key=lambda b: (b["score"], -b["turn"]), reverse=True)[:10]
        with open(LEADERBOARD_PATH, "w", encoding="utf-8") as f:
            json.dump(board, f, indent=2)

    def entity_to_dict(self, e: Entity):
        return {
            "x": e.x,
            "y": e.y,
            "hp": e.hp,
            "attack": e.attack,
            "defense": e.defense,
            "kind": e.kind,
            "alive": e.alive,
            "status": [vars(s) for s in e.status],
        }

    def dict_to_entity(self, d):
        ent = Entity(d["x"], d["y"], d["hp"], d["attack"], d["defense"], d["kind"])
        ent.alive = d["alive"]
        ent.status = [StatusEffect(**s) for s in d["status"]]
        return ent

    def is_blocked(self, x, y):
        if x < 0 or y < 0 or x >= MAP_W or y >= MAP_H:
            return True
        return self.dungeon.tiles[x][y] == 1

    def move_player(self, dx, dy):
        nx, ny = self.player.x + dx, self.player.y + dy
        if self.is_blocked(nx, ny):
            return
        target = self.enemy_at(nx, ny)
        if target:
            self.attack(self.player, target)
        else:
            self.player.x, self.player.y = nx, ny
        self.end_turn()

    def enemy_at(self, x, y) -> Optional[Entity]:
        for e in self.enemies:
            if e.alive and e.x == x and e.y == y:
                return e
        return None

    def attack(self, attacker: Entity, defender: Entity):
        dmg = max(1, attacker.attack - defender.defense)
        defender.hp -= dmg
        if attacker.kind == "enemy" and random.random() < 0.2:
            defender.status.append(StatusEffect("poison", 3, 1))
        if defender.hp <= 0:
            defender.alive = False
            if attacker.kind == "player":
                self.score += 10

    def pickup(self):
        key = (self.player.x, self.player.y)
        if key not in self.items:
            self.message = "No item here."
            return
        item = self.items.pop(key)
        if item.kind == "attack":
            self.player.attack += item.power
        elif item.kind == "defense":
            self.player.defense += item.power
        else:
            self.player.hp = min(40, self.player.hp + item.power * 2)
        self.score += item.power * 3
        self.message = f"Picked up {item.name}."
        self.end_turn()

    def end_turn(self):
        self.turn += 1
        self.player.apply_status()
        for e in self.enemies:
            if e.alive:
                e.apply_status()
        self.enemies = [e for e in self.enemies if e.alive]
        self.enemy_ai()
        if not self.enemies:
            self.message = "All enemies defeated! Press R to restart."
        if not self.player.alive:
            self.message = "You died. Press R to restart."
            self.update_leaderboard()

    def enemy_ai(self):
        for e in self.enemies:
            if not e.alive:
                continue
            dist = abs(e.x - self.player.x) + abs(e.y - self.player.y)
            if dist == 1:
                self.attack(e, self.player)
                continue
            if dist <= 8:
                dx = clamp(self.player.x - e.x, -1, 1)
                dy = clamp(self.player.y - e.y, -1, 1)
                if not self.is_blocked(e.x + dx, e.y + dy) and not self.enemy_at(
                    e.x + dx, e.y + dy
                ):
                    e.x += dx
                    e.y += dy
            elif random.random() < 0.3:
                dx, dy = random.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
                if not self.is_blocked(e.x + dx, e.y + dy):
                    e.x += dx
                    e.y += dy

    def draw(self):
        self.screen.fill(COLORS["bg"])
        offset_x = (WIDTH - MAP_W * TILE) // 2
        offset_y = (HEIGHT - MAP_H * TILE) // 2 + 10

        for x in range(MAP_W):
            for y in range(MAP_H):
                color = COLORS["wall"] if self.dungeon.tiles[x][y] == 1 else COLORS["floor"]
                rect = pygame.Rect(offset_x + x * TILE, offset_y + y * TILE, TILE, TILE)
                pygame.draw.rect(self.screen, color, rect)

        for (x, y), item in self.items.items():
            rect = pygame.Rect(offset_x + x * TILE + 6, offset_y + y * TILE + 6, 12, 12)
            pygame.draw.rect(self.screen, COLORS["item"], rect)
            if item.rarity != "common":
                pygame.draw.rect(self.screen, COLORS[item.rarity], rect, 2)

        for e in self.enemies:
            if e.alive:
                rect = pygame.Rect(offset_x + e.x * TILE + 4, offset_y + e.y * TILE + 4, 16, 16)
                pygame.draw.rect(self.screen, COLORS["enemy"], rect)

        rect = pygame.Rect(
            offset_x + self.player.x * TILE + 2, offset_y + self.player.y * TILE + 2, 20, 20
        )
        pygame.draw.rect(self.screen, COLORS["player"], rect)

        self.draw_ui()

    def draw_ui(self):
        ui_x = 16
        ui_y = 16
        stats = [
            f"HP: {self.player.hp}",
            f"ATK: {self.player.attack}",
            f"DEF: {self.player.defense}",
            f"SCORE: {self.score}",
            f"TURN: {self.turn}",
        ]
        if self.player.status:
            status_list = ", ".join(f"{s.name}({s.turns})" for s in self.player.status)
        else:
            status_list = "None"
        stats.append(f"STATUS: {status_list}")
        for i, line in enumerate(stats):
            self.screen.blit(self.font.render(line, True, COLORS["ui"]), (ui_x, ui_y + i * 18))

        msg = self.font.render(self.message, True, COLORS["ui_dim"])
        self.screen.blit(msg, (ui_x, ui_y + 110))

        self.screen.blit(self.big_font.render(TITLE, True, COLORS["ui"]), (ui_x, ui_y + 140))
        hints = [
            "WASD/Arrows: Move",
            "G: Pickup",
            "F5: Save, F9: Load",
            "R: Restart",
            "ESC: Quit",
        ]
        for i, line in enumerate(hints):
            self.screen.blit(
                self.font.render(line, True, COLORS["ui_dim"]),
                (ui_x, ui_y + 170 + i * 18),
            )

    def game_loop(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    if not self.player.alive and event.key != pygame.K_r:
                        continue
                    if event.key == pygame.K_r:
                        self.reset()
                    elif event.key in (pygame.K_w, pygame.K_UP):
                        self.move_player(0, -1)
                    elif event.key in (pygame.K_s, pygame.K_DOWN):
                        self.move_player(0, 1)
                    elif event.key in (pygame.K_a, pygame.K_LEFT):
                        self.move_player(-1, 0)
                    elif event.key in (pygame.K_d, pygame.K_RIGHT):
                        self.move_player(1, 0)
                    elif event.key == pygame.K_g:
                        self.pickup()
                    elif event.key == pygame.K_F5:
                        self.save()
                    elif event.key == pygame.K_F9:
                        self.load()

            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)


def main():
    game = Game()
    game.game_loop()


if __name__ == "__main__":
    main()
