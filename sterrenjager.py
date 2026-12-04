"""
Sterrenjager - een ruimtegame in Python met pygame.

Besturing:
  Pijltjes / WASD  bewegen
  Spatie           schieten
  P                pauze
  Esc              terug naar menu / afsluiten

Installeren en starten:
  pip install pygame
  python sterrenjager.py
"""

import json
import math
import os
import random
import sys

import pygame

BREEDTE, HOOGTE = 800, 600
FPS = 60
HIGHSCORE_BESTAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sterrenjager_highscore.json")

ZWART = (8, 10, 24)
WIT = (240, 240, 250)
GRIJS = (140, 140, 160)
CYAAN = (80, 220, 255)
GEEL = (255, 220, 80)
ORANJE = (255, 140, 40)
ROOD = (240, 70, 70)
GROEN = (90, 230, 120)
PAARS = (190, 110, 255)


# ---------------------------------------------------------------- highscore

def laad_highscore():
    try:
        with open(HIGHSCORE_BESTAND, encoding="utf-8") as f:
            return int(json.load(f).get("highscore", 0))
    except (OSError, ValueError, json.JSONDecodeError):
        return 0


def bewaar_highscore(score):
    try:
        with open(HIGHSCORE_BESTAND, "w", encoding="utf-8") as f:
            json.dump({"highscore": score}, f)
    except OSError:
        pass


# ---------------------------------------------------------------- objecten

class Ster:
    """Achtergrondster die naar beneden scrollt (parallax)."""

    def __init__(self, y=None):
        self.x = random.uniform(0, BREEDTE)
        self.y = random.uniform(0, HOOGTE) if y is None else y
        self.snelheid = random.uniform(0.5, 3)
        self.grootte = 1 if self.snelheid < 2 else 2

    def update(self, factor):
        self.y += self.snelheid * factor
        if self.y > HOOGTE:
            self.__init__(y=0)

    def teken(self, scherm):
        kleur = tuple(int(c * self.snelheid / 3) for c in WIT)
        pygame.draw.rect(scherm, kleur, (int(self.x), int(self.y), self.grootte, self.grootte))


class Speler:
    def __init__(self):
        self.x = BREEDTE / 2
        self.y = HOOGTE - 70
        self.snelheid = 6
        self.straal = 16
        self.herlaad = 0
        self.levens = 3
        self.onkwetsbaar = 0      # frames na een treffer
        self.schild = 0           # frames schild-power-up
        self.drievoudig = 0       # frames triple-shot-power-up

    def update(self, toetsen):
        dx = (toetsen[pygame.K_RIGHT] or toetsen[pygame.K_d]) - (toetsen[pygame.K_LEFT] or toetsen[pygame.K_a])
        dy = (toetsen[pygame.K_DOWN] or toetsen[pygame.K_s]) - (toetsen[pygame.K_UP] or toetsen[pygame.K_w])
        if dx and dy:
            dx, dy = dx * 0.707, dy * 0.707
        self.x = max(self.straal, min(BREEDTE - self.straal, self.x + dx * self.snelheid))
        self.y = max(HOOGTE * 0.4, min(HOOGTE - self.straal, self.y + dy * self.snelheid))
        for attr in ("herlaad", "onkwetsbaar", "schild", "drievoudig"):
            setattr(self, attr, max(0, getattr(self, attr) - 1))

    def schiet(self):
        if self.herlaad:
            return []
        self.herlaad = 10
        if self.drievoudig:
            return [Kogel(self.x, self.y - 18, hoek) for hoek in (-0.2, 0, 0.2)]
        return [Kogel(self.x, self.y - 18, 0)]

    def teken(self, scherm, tijd):
        if self.onkwetsbaar and (self.onkwetsbaar // 5) % 2:
            return  # knipperen
        x, y = self.x, self.y
        vlam = 8 + 4 * math.sin(tijd * 0.5)
        pygame.draw.polygon(scherm, ORANJE, [(x - 6, y + 12), (x + 6, y + 12), (x, y + 12 + vlam)])
        pygame.draw.polygon(scherm, CYAAN, [(x, y - 18), (x - 16, y + 14), (x, y + 6), (x + 16, y + 14)])
        pygame.draw.circle(scherm, WIT, (int(x), int(y - 2)), 4)
        if self.schild:
            kleur = GROEN if self.schild > 120 or (self.schild // 6) % 2 else ZWART
            pygame.draw.circle(scherm, kleur, (int(x), int(y)), 26, 2)


class Kogel:
    def __init__(self, x, y, hoek):
        self.x, self.y = x, y
        self.vx = math.sin(hoek) * 10
        self.vy = -math.cos(hoek) * 10
        self.straal = 3

    def update(self):
        self.x += self.vx
        self.y += self.vy

    def weg(self):
        return self.y < -10 or not -10 < self.x < BREEDTE + 10

    def teken(self, scherm):
        pygame.draw.line(scherm, GEEL, (self.x, self.y), (self.x - self.vx, self.y - self.vy), 3)


class Meteoriet:
    def __init__(self, level, x=None, y=None, grootte=None):
        self.grootte = grootte or random.choice([3, 3, 2, 2, 1])   # 3 = groot, 1 = klein
        self.straal = {1: 12, 2: 22, 3: 34}[self.grootte]
        self.x = random.uniform(self.straal, BREEDTE - self.straal) if x is None else x
        self.y = -self.straal if y is None else y
        basis = 1.5 + level * 0.35
        self.vy = random.uniform(basis, basis + 1.5) * (1.3 if self.grootte == 1 else 1)
        self.vx = random.uniform(-1.2, 1.2)
        self.hoek = random.uniform(0, math.tau)
        self.draai = random.uniform(-0.05, 0.05)
        self.levens = self.grootte
        # onregelmatige vorm
        self.punten = [(random.uniform(0.75, 1.1), i / 10 * math.tau) for i in range(10)]

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.hoek += self.draai
        if self.x < self.straal or self.x > BREEDTE - self.straal:
            self.vx *= -1

    def weg(self):
        return self.y > HOOGTE + self.straal

    def splits(self, level):
        if self.grootte == 1:
            return []
        stukken = [Meteoriet(level, self.x, self.y, self.grootte - 1) for _ in range(2)]
        stukken[0].vx, stukken[1].vx = -abs(stukken[0].vx) - 1, abs(stukken[1].vx) + 1
        return stukken

    def teken(self, scherm):
        vorm = [(self.x + math.cos(a + self.hoek) * self.straal * r,
                 self.y + math.sin(a + self.hoek) * self.straal * r) for r, a in self.punten]
        pygame.draw.polygon(scherm, (110, 90, 80), vorm)
        pygame.draw.polygon(scherm, (170, 150, 130), vorm, 2)


class PowerUp:
    SOORTEN = {
        "schild": (GROEN, "S"),
        "drievoudig": (PAARS, "3"),
        "leven": (ROOD, "+"),
    }

    def __init__(self, x, y):
        self.soort = random.choices(list(self.SOORTEN), weights=[4, 4, 1])[0]
        self.x, self.y = x, y
        self.straal = 12

    def update(self):
        self.y += 2

    def weg(self):
        return self.y > HOOGTE + 20

    def teken(self, scherm, font, tijd):
        kleur, letter = self.SOORTEN[self.soort]
        r = self.straal + 2 * math.sin(tijd * 0.15)
        pygame.draw.circle(scherm, kleur, (int(self.x), int(self.y)), int(r), 2)
        tekst = font.render(letter, True, kleur)
        scherm.blit(tekst, tekst.get_rect(center=(self.x, self.y)))


class Deeltje:
    def __init__(self, x, y, kleur):
        hoek = random.uniform(0, math.tau)
        snel = random.uniform(1, 5)
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(hoek) * snel, math.sin(hoek) * snel
        self.leven = random.randint(20, 40)
        self.kleur = kleur

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.95
        self.vy *= 0.95
        self.leven -= 1

    def teken(self, scherm):
        pygame.draw.circle(scherm, self.kleur, (int(self.x), int(self.y)), max(1, self.leven // 12))


def raakt(a, b):
    return math.hypot(a.x - b.x, a.y - b.y) < a.straal + b.straal


# ---------------------------------------------------------------- game

class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Sterrenjager")
        self.scherm = pygame.display.set_mode((BREEDTE, HOOGTE))
        self.klok = pygame.time.Clock()
        self.font_groot = pygame.font.SysFont("arial", 64, bold=True)
        self.font = pygame.font.SysFont("arial", 26)
        self.font_klein = pygame.font.SysFont("arial", 18, bold=True)
        self.sterren = [Ster() for _ in range(120)]
        self.highscore = laad_highscore()
        self.toestand = "menu"
        self.tijd = 0
        self.nieuw_spel()

    def nieuw_spel(self):
        self.speler = Speler()
        self.kogels, self.meteorieten, self.powerups, self.deeltjes = [], [], [], []
        self.score = 0
        self.level = 1
        self.level_melding = 120
        self.spawn_teller = 0
        self.schudden = 0
        self.nieuw_record = False

    # ---------- invoer

    def verwerk_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.stop()
            if event.type != pygame.KEYDOWN:
                continue
            if self.toestand == "menu":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.nieuw_spel()
                    self.toestand = "spelen"
                elif event.key == pygame.K_ESCAPE:
                    self.stop()
            elif self.toestand == "spelen":
                if event.key == pygame.K_p:
                    self.toestand = "pauze"
                elif event.key == pygame.K_ESCAPE:
                    self.toestand = "menu"
            elif self.toestand == "pauze":
                if event.key in (pygame.K_p, pygame.K_SPACE):
                    self.toestand = "spelen"
                elif event.key == pygame.K_ESCAPE:
                    self.toestand = "menu"
            elif self.toestand == "gameover":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.nieuw_spel()
                    self.toestand = "spelen"
                elif event.key == pygame.K_ESCAPE:
                    self.toestand = "menu"

    # ---------- logica

    def explosie(self, x, y, kleur, aantal=20):
        self.deeltjes.extend(Deeltje(x, y, kleur) for _ in range(aantal))

    def update_spel(self):
        toetsen = pygame.key.get_pressed()
        self.speler.update(toetsen)
        if toetsen[pygame.K_SPACE]:
            self.kogels.extend(self.speler.schiet())

        # nieuwe meteorieten, sneller naarmate het level stijgt
        self.spawn_teller -= 1
        if self.spawn_teller <= 0:
            self.meteorieten.append(Meteoriet(self.level))
            self.spawn_teller = max(15, 70 - self.level * 6)

        for groep in (self.kogels, self.meteorieten, self.powerups, self.deeltjes):
            for obj in groep:
                obj.update()
        self.kogels = [k for k in self.kogels if not k.weg()]
        self.meteorieten = [m for m in self.meteorieten if not m.weg()]
        self.powerups = [p for p in self.powerups if not p.weg()]
        self.deeltjes = [d for d in self.deeltjes if d.leven > 0]

        # kogels tegen meteorieten
        nieuwe = []
        for m in self.meteorieten:
            for k in self.kogels:
                if raakt(k, m):
                    self.kogels.remove(k)
                    m.levens -= 1
                    self.explosie(k.x, k.y, GEEL, 5)
                    break
            if m.levens <= 0:
                self.score += {1: 30, 2: 20, 3: 10}[m.grootte] * self.level
                self.explosie(m.x, m.y, ORANJE, 10 + m.grootte * 8)
                nieuwe.extend(m.splits(self.level))
                if random.random() < 0.08:
                    self.powerups.append(PowerUp(m.x, m.y))
        self.meteorieten = [m for m in self.meteorieten if m.levens > 0] + nieuwe

        # meteorieten tegen speler
        for m in self.meteorieten[:]:
            if raakt(m, self.speler):
                if self.speler.schild:
                    self.meteorieten.remove(m)
                    self.explosie(m.x, m.y, GROEN, 15)
                    self.score += 5
                elif not self.speler.onkwetsbaar:
                    self.meteorieten.remove(m)
                    self.speler.levens -= 1
                    self.speler.onkwetsbaar = 120
                    self.schudden = 20
                    self.explosie(self.speler.x, self.speler.y, CYAAN, 40)
                    if self.speler.levens <= 0:
                        self.einde_spel()
                        return

        # power-ups oppakken
        for p in self.powerups[:]:
            if raakt(p, self.speler):
                self.powerups.remove(p)
                if p.soort == "leven":
                    self.speler.levens = min(5, self.speler.levens + 1)
                else:
                    setattr(self.speler, p.soort, 600)  # 10 seconden
                self.explosie(p.x, p.y, PowerUp.SOORTEN[p.soort][0], 15)

        # level omhoog elke 500 punten
        nieuw_level = 1 + self.score // 500
        if nieuw_level > self.level:
            self.level = nieuw_level
            self.level_melding = 120

        self.level_melding = max(0, self.level_melding - 1)
        self.schudden = max(0, self.schudden - 1)

    def einde_spel(self):
        self.toestand = "gameover"
        if self.score > self.highscore:
            self.highscore = self.score
            self.nieuw_record = True
            bewaar_highscore(self.score)

    # ---------- tekenen

    def tekst(self, inhoud, font, kleur, center):
        opp = font.render(inhoud, True, kleur)
        self.scherm.blit(opp, opp.get_rect(center=center))

    def teken_hud(self):
        self.scherm.blit(self.font_klein.render(f"SCORE {self.score}", True, WIT), (12, 10))
        self.scherm.blit(self.font_klein.render(f"LEVEL {self.level}", True, GEEL), (12, 32))
        rec = self.font_klein.render(f"RECORD {max(self.highscore, self.score)}", True, GRIJS)
        self.scherm.blit(rec, rec.get_rect(midtop=(BREEDTE / 2, 10)))
        for i in range(self.speler.levens):
            x = BREEDTE - 24 - i * 26
            pygame.draw.polygon(self.scherm, CYAAN, [(x, 12), (x - 9, 30), (x, 25), (x + 9, 30)])
        y = 56
        for attr, kleur, naam in (("schild", GROEN, "SCHILD"), ("drievoudig", PAARS, "TRIPLE")):
            rest = getattr(self.speler, attr)
            if rest:
                self.scherm.blit(self.font_klein.render(naam, True, kleur), (12, y))
                pygame.draw.rect(self.scherm, kleur, (90, y + 6, rest // 6, 8))
                y += 22

    def teken(self):
        self.scherm.fill(ZWART)
        for s in self.sterren:
            s.teken(self.scherm)

        if self.toestand in ("spelen", "pauze", "gameover"):
            for groep in (self.deeltjes, self.kogels, self.meteorieten):
                for obj in groep:
                    obj.teken(self.scherm)
            for p in self.powerups:
                p.teken(self.scherm, self.font_klein, self.tijd)
            if self.toestand != "gameover":
                self.speler.teken(self.scherm, self.tijd)
            self.teken_hud()
            if self.level_melding and self.toestand == "spelen":
                self.tekst(f"LEVEL {self.level}", self.font_groot, GEEL, (BREEDTE / 2, HOOGTE / 2 - 40))

        if self.toestand == "menu":
            self.tekst("STERRENJAGER", self.font_groot, CYAAN, (BREEDTE / 2, 170))
            self.tekst("Pijltjes/WASD: bewegen    Spatie: schieten    P: pauze",
                       self.font_klein, GRIJS, (BREEDTE / 2, 280))
            self.tekst("Power-ups:  S = schild   3 = drievoudig schot   + = extra leven",
                       self.font_klein, GRIJS, (BREEDTE / 2, 310))
            self.tekst(f"Record: {self.highscore}", self.font, GEEL, (BREEDTE / 2, 380))
            if (self.tijd // 30) % 2:
                self.tekst("Druk op ENTER om te starten", self.font, WIT, (BREEDTE / 2, 450))
        elif self.toestand == "pauze":
            self.tekst("PAUZE", self.font_groot, WIT, (BREEDTE / 2, HOOGTE / 2 - 20))
            self.tekst("P om verder te spelen, Esc voor menu", self.font, GRIJS, (BREEDTE / 2, HOOGTE / 2 + 40))
        elif self.toestand == "gameover":
            self.tekst("GAME OVER", self.font_groot, ROOD, (BREEDTE / 2, 200))
            self.tekst(f"Score: {self.score}   Level: {self.level}", self.font, WIT, (BREEDTE / 2, 290))
            if self.nieuw_record:
                self.tekst("NIEUW RECORD!", self.font, GEEL, (BREEDTE / 2, 335))
            self.tekst("ENTER: opnieuw    Esc: menu", self.font, GRIJS, (BREEDTE / 2, 420))

        # schermschudden bij een treffer
        if self.schudden:
            kopie = self.scherm.copy()
            self.scherm.fill(ZWART)
            self.scherm.blit(kopie, (random.randint(-6, 6), random.randint(-6, 6)))

        pygame.display.flip()

    # ---------- hoofdlus

    def stop(self):
        pygame.quit()
        sys.exit()

    def run(self, max_frames=None):
        while max_frames is None or self.tijd < max_frames:
            self.verwerk_events()
            factor = 0.3 if self.toestand == "pauze" else 1 + (self.level - 1) * 0.15
            for s in self.sterren:
                s.update(factor if self.toestand != "menu" else 0.5)
            if self.toestand == "spelen":
                self.update_spel()
            self.teken()
            self.tijd += 1
            self.klok.tick(FPS)


if __name__ == "__main__":
    Game().run()
