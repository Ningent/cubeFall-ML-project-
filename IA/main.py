import pygame
import math
import pytrace
import os


def isRewarding(value):
    try:
        with open("reward.txt", "r") as file:
            old_value = float(file.read().strip())
    except FileNotFoundError:
        old_value = 0.0

    with open("reward.txt", "w") as file:
        file.write(str(old_value + value))

    print("fichier main.py fun isRewarding -> 1")


pygame.init()

IA_MODE = True
ZOOM_FACTOR = 86 / 814 if IA_MODE else 1.0

# Taille de base du jeu (monde logique)
BASE_WIDTH = 500
BASE_HEIGHT = 814
WIDTH = int(BASE_WIDTH * ZOOM_FACTOR)
HEIGHT = int(BASE_HEIGHT * ZOOM_FACTOR)

pygame.display.set_caption("GameBot")
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.NOFRAME)

bg = pygame.image.load(pytrace.resource_path("img/bg.jpg"))
bg = pygame.transform.scale(bg, (WIDTH, HEIGHT))
screenY = 0

rectWidth = int(86 * ZOOM_FACTOR)
rectHeight = int(86 * ZOOM_FACTOR)
rectX = int((WIDTH / 2) - (rectWidth / 2))
rectY = int((HEIGHT / 2) - (rectHeight / 2) - 150 * ZOOM_FACTOR)

brique = pygame.image.load(pytrace.resource_path('img/brique.jpg'))
brique = pygame.transform.scale(brique, (rectWidth, rectHeight))
angle = 0.0
angleVar = True

briqueLUT = pygame.time.get_ticks()
briqueCld = 10
briqueFalling = False
briqueSpeed = 2 * ZOOM_FACTOR
brique_dx = 0
brique_dy = 0

heliLUT = pygame.time.get_ticks()
heliCLD = 25
heliX = int((WIDTH / 2) - (rectWidth / 2) - 65 * ZOOM_FACTOR)
heliY = int((HEIGHT / 2) - (rectHeight / 2) - 290 * ZOOM_FACTOR)

frame_count = 8
heliFrames = []
for i in range(frame_count):
    path = pytrace.resource_path(f"img/heliFrames/helicopter_{i + 1}.png")
    heli = pygame.image.load(path).convert_alpha()
    heli = pygame.transform.scale(heli, (int(350 * ZOOM_FACTOR), int(150 * ZOOM_FACTOR)))
    heli = pygame.transform.flip(heli, 180, 0)
    heliFrames.append(heli)

heli_index = 0
lsBuild = []

sol_rect = pygame.Rect(0, HEIGHT - int(50 * ZOOM_FACTOR), WIDTH, int(10 * ZOOM_FACTOR))

# === Plateforme de sol ===
plat = pygame.image.load(pytrace.resource_path("img/brique.jpg"))
platWidht = rectWidth
platHeight = rectHeight
plat = pygame.transform.scale(plat, (platWidht, platHeight))
platX = int((WIDTH / 2) - (rectWidth / 2))
platY = int(HEIGHT - (platHeight / 2))

MAX_BLOCKS = 3  # nombre maximum de briques affichées

run = True
while run:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            run = False
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if not briqueFalling:
                radian = math.radians(angle)
                brique_dx = math.sin(radian) * briqueSpeed
                brique_dy = math.cos(radian) * briqueSpeed
                briqueFalling = True

    screen.fill((125, 200, 212))
    screen.blit(bg, (0, screenY))

    for image, pos, angle_brique in lsBuild:
        screen.blit(image, pos)

    briqueTNow = pygame.time.get_ticks()
    screen.blit(plat, (platX, platY))

    if not briqueFalling:
        if briqueTNow - briqueLUT >= briqueCld:
            if angle <= 45 and angleVar:
                angle += 0.5
                if angle > 45:
                    angleVar = False
            elif not angleVar and angle >= -45.0:
                angle -= 0.5
                if angle < -45.0:
                    angleVar = True
            briqueLUT = briqueTNow

        brique_rota = pygame.transform.rotate(brique, angle)
        rotated_rect = brique_rota.get_rect(center=(rectX + rectWidth / 2, rectY + rectHeight / 2))
        screen.blit(brique_rota, (rotated_rect.x, rotated_rect.y))

    else:
        rectX += brique_dx
        rectY += brique_dy

        falling_angle = math.degrees(math.atan2(brique_dx, brique_dy))
        falling_rota = pygame.transform.rotate(brique, falling_angle)
        falling_rect = falling_rota.get_rect(center=(rectX + rectWidth / 2, rectY + rectHeight / 2))
        screen.blit(falling_rota, (falling_rect.x, falling_rect.y))

        touching_build = False
        brique_mask = pygame.mask.from_surface(falling_rota)

        for image, pos, _ in lsBuild:
            build_mask = pygame.mask.from_surface(image)
            offset_x = int(pos[0] - falling_rect.x)
            offset_y = int(pos[1] - falling_rect.y)
            if brique_mask.overlap(build_mask, (offset_x, offset_y)):
                touching_build = True
                break

        if falling_rect.bottom >= sol_rect.top or touching_build:
            # Calcul du reward
            if len(lsBuild) > 0:
                last_angle = lsBuild[-1][2]
                if abs(falling_angle - last_angle) < 5:
                    isRewarding(5)
                else:
                    isRewarding(1)
            else:
                isRewarding(1)

            rectX -= brique_dx
            rectY -= brique_dy
            briqueFalling = False
            rectY -= 2 * ZOOM_FACTOR

            # Créer la brique finale
            build = pygame.image.load(pytrace.resource_path("img/brique.jpg"))
            build = pygame.transform.scale(build, (rectWidth, rectHeight))
            build_rota = pygame.transform.rotate(build, falling_angle)
            rotated_build_rect = build_rota.get_rect(center=(rectX + rectWidth / 2, rectY + rectHeight / 2))

            # Ajouter la brique et limiter le nombre
            lsBuild.append((build_rota, rotated_build_rect.topleft, falling_angle))
            if len(lsBuild) > MAX_BLOCKS:
                lsBuild = lsBuild[-MAX_BLOCKS:]

            # Réinitialiser la position de la prochaine brique
            rectX = int((WIDTH / 2) - (rectWidth / 2))
            rectY = int((HEIGHT / 2) - (rectHeight / 2) - 150 * ZOOM_FACTOR)
            screenY += int(100 * ZOOM_FACTOR)
            angle = 0.0
            angleVar = True

            # Ajuster verticalement les briques
            limit_top = int(200 * ZOOM_FACTOR)
            new_lsBuild = []
            for image, (x, y), angle_brique in lsBuild:
                if y + 75 * ZOOM_FACTOR < limit_top:
                    continue
                else:
                    new_lsBuild.append((image, (x, y + 75 * ZOOM_FACTOR), angle_brique))
            lsBuild = [(image, (x, y), angle_brique) for image, (x, y), angle_brique in new_lsBuild if y < HEIGHT]

    # Animation hélicoptère
    helicoTNow = pygame.time.get_ticks()
    if helicoTNow - heliLUT >= heliCLD:
        heli_index = (heli_index + 1) % frame_count
        heliLUT = helicoTNow

    # Game Over si angle trop grand
    for img, pos, angle_brique in lsBuild:
        if abs(angle_brique) > 10:
            print("Angle >> Error : Game Over ! Reinitialisation")
            isRewarding(-1)
            lsBuild = []
            rectX = int((WIDTH / 2) - (rectWidth / 2))
            rectY = int((HEIGHT / 2) - (rectHeight / 2) - 150 * ZOOM_FACTOR)
            angle = 0.0
            angleVar = True
            screenY = 0
            briqueFalling = False

    screen.blit(heliFrames[heli_index], (heliX, heliY))
    pygame.display.flip()

isRewarding(-1)
# pygame.quit()
