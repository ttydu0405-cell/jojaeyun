import pygame
import random
import math
import time

# 1. 게임 초기화
pygame.init()

# 2. 색상 정의
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
MAGENTA = (255, 0, 255)
ORANGE = (255, 165, 0)
DARK_GRAY = (50, 50, 50) 
LIGHT_GRAY = (100, 100, 100)
LASER_COLOR = (255, 50, 50) 
LASER_WARNING_COLOR = (150, 0, 0) 
PURPLE = (150, 0, 255) # Center Shot 색상
AIM_COLOR = (255, 150, 255) # 조준선 색상

# 3. 화면 설정
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("360도 회피 게임 (Dodge Game) v14.0 (Center Shot Final Rework)") # 버전 업데이트
clock = pygame.time.Clock()

# 4. 상수 설정
PLAYER_RADIUS = 10
INITIAL_ENEMY_SPEED = 3.0
ENEMY_SIZE = 15
DIFFICULTY_INCREASE_INTERVAL = 10000 
WAVE_INTERVAL = 30000 
SCORE_PER_SECOND = 10
INITIAL_SPAWN_RATE = 700 

PLAY_AREA_RADIUS = 300 
PLAY_AREA_CENTER = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
WAVE_WARNING_TIME = 2000 
SNIPER_AIM_DURATION = 1000 # 총 조준 시간 (1초)
SNIPER_LOCK_DURATION = 100 # 발사 직전 조준선이 멈추는 시간 (0.1초)
SNIPER_FIRE_SPEED = 15.0 
BOMB_TRACKING_SPEED = 1.0 
LASER_WARNING_DURATION = 800 
LASER_DURATION = 150 
LASER_WAVE_COUNT = 5 
LASER_THICKNESS = 250 

# 📌 Center Shot 관련 상수
CENTER_SHOT_COUNT = 10 
CENTER_SHOT_DELAY = 200 # 발사 간격 (ms) - 예약 시간
CENTER_SHOT_AIM_DURATION = 200 # 궤적 표시 후 발사 지연 시간 (0.2초)
CENTER_SHOT_SPEED = 25.0 
CENTER_SHOT_SIZE = 8 
CENTER_SHOT_OUTER_RADIUS = 500 # 화면 밖 시작점 (충분히 크게)

# 5. 플레이어 클래스 정의 (이전과 동일)
class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.radius = PLAYER_RADIUS 
        self.image = pygame.Surface([self.radius * 2, self.radius * 2], pygame.SRCALPHA)
        pygame.draw.circle(self.image, BLUE, (self.radius, self.radius), self.radius)
        self.rect = self.image.get_rect()
        self.rect.center = PLAY_AREA_CENTER

    def update(self):
        pos = pygame.mouse.get_pos()
        distance = math.sqrt((pos[0] - PLAY_AREA_CENTER[0])**2 + (pos[1] - PLAY_AREA_CENTER[1])**2)
        
        if distance > PLAY_AREA_RADIUS - self.radius:
            angle = math.atan2(pos[1] - PLAY_AREA_CENTER[1], pos[0] - PLAY_AREA_CENTER[0])
            self.rect.centerx = PLAY_AREA_CENTER[0] + (PLAY_AREA_RADIUS - self.radius) * math.cos(angle)
            self.rect.centery = PLAY_AREA_CENTER[1] + (PLAY_AREA_RADIUS - self.radius) * math.sin(angle)
        else:
            self.rect.center = pos

# 6. 장애물 클래스 정의 
class Enemy(pygame.sprite.Sprite):
    def __init__(self, current_speed, enemy_type='normal', angle=None, target_pos=None): # target_pos 인자 추가
        super().__init__()
        self.exploded = False
        self.kill_timer = 0
        self.size = ENEMY_SIZE
        self.speed = current_speed
        self.enemy_type = enemy_type
        self.target_pos = target_pos if target_pos else PLAY_AREA_CENTER # 일반 적의 기본 타겟
        self.spawn_time = pygame.time.get_ticks()
        self.frame_count = 0  
        self.is_moving = True 
        
        # 📌 Center Shot 전용 변수
        self.is_aiming = False 
        self.fire_time = 0
        
        if self.enemy_type == 'normal': self.color = RED; self.size = ENEMY_SIZE
        elif self.enemy_type == 'homer': self.color = YELLOW; self.size = ENEMY_SIZE + 5; self.speed *= 1.3; self.tracking_delay = 30; self.lifetime = 5000 
        elif self.enemy_type == 'sniper': 
            self.color = MAGENTA; self.size = ENEMY_SIZE; self.speed = SNIPER_FIRE_SPEED 
            self.aim_end_time = self.spawn_time + SNIPER_AIM_DURATION
            self.lock_end_time = self.aim_end_time - SNIPER_LOCK_DURATION
            self.is_moving = False 
            self.image_visible = pygame.Surface([self.size, self.size]); self.image_visible.fill(self.color)
            self.image_invisible = pygame.Surface([self.size, self.size], pygame.SRCALPHA)
            self.image = self.image_invisible
            self.target_pos = player.rect.center
            
        elif self.enemy_type == 'bomb': 
            self.color = ORANGE; self.size = ENEMY_SIZE * 2
            self.countdown = 2000
            self.explosion_radius = 110
            self.tracking_active = True
            
        elif self.enemy_type == 'centershot':
            self.color = PURPLE; self.size = CENTER_SHOT_SIZE
            self.speed = CENTER_SHOT_SPEED
            self.is_moving = False # 초기에는 멈춰있음
            self.is_aiming = True # 조준 시작
            self.fire_time = self.spawn_time + CENTER_SHOT_AIM_DURATION
            
        if self.enemy_type != 'sniper':
            if self.enemy_type == 'centershot':
                self.image = pygame.Surface([self.size * 2, self.size * 2], pygame.SRCALPHA)
                pygame.draw.circle(self.image, self.color, (self.size, self.size), self.size)
                # 📌 Center Shot: 화면 밖에서 안쪽으로 날아오도록 시작 위치 설정
                if angle is not None:
                    # target_pos(플레이어 위치)를 향하는 벡터의 역방향으로 화면 밖 시작점 계산
                    start_x = PLAY_AREA_CENTER[0] + CENTER_SHOT_OUTER_RADIUS * math.cos(angle - math.pi) # 역방향
                    start_y = PLAY_AREA_CENTER[1] + CENTER_SHOT_OUTER_RADIUS * math.sin(angle - math.pi) # 역방향
                    self.rect.center = (start_x, start_y)
                    
                    # 속도는 플레이어 방향 (angle)
                    self.vel_x = self.speed * math.cos(angle)
                    self.vel_y = self.speed * math.sin(angle)
                else:
                    # 안전 장치
                    self.rect.center = PLAY_AREA_CENTER
                    self.vel_x, self.vel_y = 0, 0
                return
            else:
                self.image = pygame.Surface([self.size, self.size])
                self.image.fill(self.color)
            
        self.rect = self.image.get_rect()
        
        # Bomb 로직 (유지)
        if self.enemy_type == 'bomb':
            min_x = int(SCREEN_WIDTH * 0.1); max_x = int(SCREEN_WIDTH * 0.9)
            min_y = int(SCREEN_HEIGHT * 0.1); max_y = int(SCREEN_HEIGHT * 0.9)
            self.rect.x = random.randrange(min_x, max_x)
            self.rect.y = random.randrange(min_y, max_y)
            target_x, target_y = player.rect.center
            dx = target_x - self.rect.x; dy = target_y - self.rect.y
            angle = math.atan2(dy, dx)
            self.vel_x = BOMB_TRACKING_SPEED * math.cos(angle)
            self.vel_y = BOMB_TRACKING_SPEED * math.sin(angle)
            return
        
        # 일반/Spiral/Homer/Sniper 시작 위치 설정 (유지)
        if angle is not None:
            start_radius = PLAY_AREA_RADIUS + 50 
            self.rect.centerx = PLAY_AREA_CENTER[0] + start_radius * math.cos(angle)
            self.rect.centery = PLAY_AREA_CENTER[1] + start_radius * math.sin(angle)
            
            if self.enemy_type == 'sniper': self.vel_x, self.vel_y = 0, 0; return 
            
            target_x, target_y = PLAY_AREA_CENTER
        else:
            outer_radius = PLAY_AREA_RADIUS + 50
            angle = random.uniform(0, 2 * math.pi)
            self.rect.centerx = PLAY_AREA_CENTER[0] + outer_radius * math.cos(angle)
            self.rect.centery = PLAY_AREA_CENTER[1] + outer_radius * math.sin(angle)
            target_x, target_y = random.randrange(SCREEN_WIDTH), random.randrange(SCREEN_HEIGHT)
            
            if self.enemy_type == 'sniper': self.vel_x, self.vel_y = 0, 0; return 
            elif self.enemy_type == 'homer': target_x, target_y = player.rect.center

        dx = target_x - self.rect.x; dy = target_y - self.rect.y
        angle = math.atan2(dy, dx)
        self.vel_x = self.speed * math.cos(angle)
        self.vel_y = self.speed * math.sin(angle)

    def update(self):
        current_time = pygame.time.get_ticks()
        
        if self.exploded and current_time > self.kill_timer: self.kill(); return

        # 📌 Center Shot 업데이트 로직 수정
        if self.enemy_type == 'centershot':
            if self.is_aiming and current_time >= self.fire_time:
                # 발사!
                self.is_aiming = False
                self.is_moving = True
            
            if self.is_moving:
                self.rect.x += self.vel_x; self.rect.y += self.vel_y
                
            # 조준 중에는 움직이지 않고, 충돌 감지를 피하기 위해 플레이 영역 밖에 유지
            if not self.is_moving:
                return

        # Sniper, Homer, Bomb 로직 (유지)
        # ... (이전 코드 유지)
        elif self.enemy_type == 'sniper':
            if not self.is_moving:
                if current_time < self.lock_end_time: 
                     self.target_pos = player.rect.center 
                if current_time > self.aim_end_time:
                    self.is_moving = True; self.image = self.image_visible
                    if self.target_pos is None: self.target_pos = PLAY_AREA_CENTER
                    dx = self.target_pos[0] - self.rect.centerx; dy = self.target_pos[1] - self.rect.centery
                    angle = math.atan2(dy, dx)
                    self.vel_x = self.speed * math.cos(angle); self.vel_y = self.speed * math.sin(angle)
        elif self.enemy_type == 'homer':
            if current_time - self.spawn_time > self.lifetime: self.kill(); return
            self.frame_count += 1
            if self.frame_count >= self.tracking_delay:
                self.target_pos = player.rect.center 
                dx = self.target_pos[0] - self.rect.centerx; dy = self.target_pos[1] - self.rect.centery
                new_angle = math.atan2(dy, dx)
                self.vel_x = self.speed * math.cos(new_angle); self.vel_y = self.speed * math.sin(new_angle)
                self.frame_count = 0
        elif self.enemy_type == 'bomb' and not self.exploded:
            time_left = self.countdown - (current_time - self.spawn_time)
            if time_left <= 0:
                self.exploded = True
                self.image = pygame.Surface([self.explosion_radius * 2, self.explosion_radius * 2], pygame.SRCALPHA)
                pygame.draw.circle(self.image, (255, 50, 50, 150), (self.explosion_radius, self.explosion_radius), self.explosion_radius) 
                center = self.rect.center
                self.rect = self.image.get_rect(); self.rect.center = center
                self.kill_timer = current_time + 500 
            elif time_left < 1000 and (current_time // 100) % 2 == 0: self.image.fill(WHITE)
            else: self.image.fill(self.color)
            if not self.exploded:
                self.rect.x += self.vel_x; self.rect.y += self.vel_y
                self.rect.clamp_ip(screen.get_rect())
        # ... (이전 코드 유지)
            
        if self.is_moving and self.enemy_type not in ['bomb', 'centershot']: 
            self.rect.x += self.vel_x; self.rect.y += self.vel_y
        
        if self.enemy_type not in ['bomb', 'laser'] and (self.rect.right < -50 or self.rect.left > SCREEN_WIDTH + 50 or \
           self.rect.bottom < -50 or self.rect.top > SCREEN_HEIGHT + 50): 
            self.kill()

# 6-3. 레이저 클래스 정의 (유지)
class Laser(pygame.sprite.Sprite):
    def __init__(self, angle, warning_time, active_time):
        super().__init__()
        self.angle = angle 
        self.thickness = LASER_THICKNESS
        self.spawn_time = pygame.time.get_ticks()
        self.warning_end = self.spawn_time + warning_time
        self.active_end = self.warning_end + active_time
        self.is_active = False
        self.rect = pygame.Rect(0, 0, 0, 0)
        
        self.start_pos, self.end_pos = self.calculate_laser_endpoints(angle)

    def calculate_laser_endpoints(self, angle):
        center_x, center_y = SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2
        perp_angle = angle + math.pi / 2 
        length = max(SCREEN_WIDTH, SCREEN_HEIGHT) * 1.5
        
        start_x = center_x + length * math.cos(perp_angle)
        start_y = center_y + length * math.sin(perp_angle)
        
        end_x = center_x - length * math.cos(perp_angle)
        end_y = center_y - length * math.sin(perp_angle)
        
        return (start_x, start_y), (end_x, end_y)

    def update(self):
        current_time = pygame.time.get_ticks()
        if current_time > self.active_end:
            self.kill()
            return

        if current_time >= self.warning_end and not self.is_active:
            self.is_active = True
        
        if not self.is_active:
            self.rect.x = -100 

    def draw(self, surface):
        if self.is_active:
            pygame.draw.line(surface, LASER_COLOR, self.start_pos, self.end_pos, self.thickness)
        else:
            pygame.draw.line(surface, LASER_WARNING_COLOR, self.start_pos, self.end_pos, self.thickness)
            
# 7. 충돌 감지 함수 (유지)
def check_bomb_collision(player_sprite, bomb_group):
    global game_over, score, start_time
    for bomb in bomb_group:
        if bomb.exploded:
            distance = math.sqrt(
                (player_sprite.rect.centerx - bomb.rect.centerx)**2 + 
                (player_sprite.rect.centery - bomb.rect.centery)**2
            )
            if distance < bomb.explosion_radius + player_sprite.radius: 
                game_over = True
                return True
    return False

def check_laser_collision(player_sprite, laser_group):
    global game_over
    for laser in laser_group:
        if laser.is_active: 
            px, py = player_sprite.rect.center
            x1, y1 = laser.start_pos
            x2, y2 = laser.end_pos
            
            dx, dy = x2 - x1, y2 - y1
            length_sq = dx*dx + dy*dy
            
            t = ((px - x1) * dx + (py - y1) * dy) / length_sq
            
            if t < 0: closest_x, closest_y = x1, y1
            elif t > 1: closest_x, closest_y = x2, y2
            else: closest_x = x1 + t * dx; closest_y = y1 + t * dy
            
            distance = math.sqrt((px - closest_x)**2 + (py - closest_y)**2)
            
            laser_thickness = LASER_THICKNESS
            if distance < laser_thickness / 2 + player_sprite.radius:
                game_over = True
                return True
    return False

# 8. 웨이브 생성 함수

def spawn_spiral_wave(current_speed):
    global wave_enemies_to_spawn, wave_start_time, wave_index
    num_enemies = 30; angle_step = 2 * math.pi / 20 
    wave_enemies_to_spawn = []; wave_start_time = pygame.time.get_ticks(); 
    wave_index = 0 
    for i in range(num_enemies):
        angle = i * angle_step; spawn_delay = i * 80 
        wave_enemies_to_spawn.append({'time': spawn_delay, 'angle': angle, 'type': 'normal', 'speed_mult': 0.8})

def spawn_bomb_wave(current_speed):
    num_bombs = max(5, int(current_speed * 1.0)) 
    for _ in range(num_bombs):
        new_bomb = Enemy(0, 'bomb') 
        all_sprites.add(new_bomb); enemies.add(new_bomb)

def spawn_laser_wave(current_speed):
    global wave_laser_to_spawn, wave_start_time, wave_index
    
    wave_laser_to_spawn = []
    wave_start_time = pygame.time.get_ticks()
    wave_index = 0
    
    angles = []
    for _ in range(LASER_WAVE_COUNT):
        laser_angle = random.uniform(0, 2 * math.pi)
        angles.append(laser_angle)

    for i in range(LASER_WAVE_COUNT):
        angle = angles[i]
        spawn_delay = i * 600
        wave_laser_to_spawn.append({'time': spawn_delay, 'angle': angle})
        
# 📌 Center Shot 웨이브 함수 재수정: 플레이어 위치를 타겟으로 예약
def spawn_center_shot_wave(current_speed):
    global wave_enemies_to_spawn, wave_start_time, wave_index
    
    wave_enemies_to_spawn = []; wave_start_time = pygame.time.get_ticks(); 
    wave_index = 0
    
    # 웨이브 시작 시 플레이어 위치를 타겟으로 고정
    player_center = player.rect.center
    
    for i in range(CENTER_SHOT_COUNT):
        spawn_delay = i * CENTER_SHOT_DELAY
        
        # 각 총알이 발사될 때마다 플레이어의 현재 위치를 타겟으로 설정
        # (Center Shot은 발사 순간 궤적을 고정해야 하므로, 여기서 각도를 계산합니다.)
        dx = player_center[0] - PLAY_AREA_CENTER[0]
        dy = player_center[1] - PLAY_AREA_CENTER[1]
        target_angle = math.atan2(dy, dx)
        
        wave_enemies_to_spawn.append({
            'time': spawn_delay, 
            'angle': target_angle, # 발사 궤적
            'type': 'centershot', 
            'speed_mult': 1.0
        })

def start_wave_warning():
    global last_wave_time, wave_warning_end_time
    last_wave_time = pygame.time.get_ticks() 
    wave_warning_end_time = last_wave_time + WAVE_WARNING_TIME 

def start_wave_event(current_speed):
    roll = random.random()
    if roll < 0.3: spawn_spiral_wave(current_speed); return "SPIRAL ATTACK!"
    elif roll < 0.55: spawn_bomb_wave(current_speed); return "BOMB DROP!"
    elif roll < 0.8: spawn_laser_wave(current_speed); return "LASER STRIKE!"
    else: spawn_center_shot_wave(current_speed); return "CENTER SHOT!"

def draw_text(surf, text, size, x, y, color=WHITE):
    font = pygame.font.Font(None, size); text_surface = font.render(text, True, color)
    text_rect = text_surface.get_rect(); text_rect.center = (x, y)
    surf.blit(text_surface, text_rect); return text_surface.get_height()

def reset_game():
    global game_over, score, start_time, last_enemy_time, last_difficulty_increase_time, last_wave_time
    global current_enemy_speed, enemy_spawn_rate, wave_enemies_to_spawn, wave_start_time, wave_index, player
    global wave_warning_end_time, wave_in_progress, current_wave_event, wave_laser_to_spawn
    
    game_over = False; score = 0
    start_time = pygame.time.get_ticks()
    last_enemy_time = start_time; last_difficulty_increase_time = start_time; last_wave_time = start_time 
    wave_warning_end_time = 0; wave_in_progress = False; current_wave_event = ""
    current_enemy_speed = INITIAL_ENEMY_SPEED; enemy_spawn_rate = INITIAL_SPAWN_RATE
    wave_enemies_to_spawn = []; wave_laser_to_spawn = []; wave_start_time = 0; wave_index = 0
    
    for sprite in all_sprites: sprite.kill()
    player = Player()
    all_sprites.add(player); enemies.empty(); bombs.empty(); lasers.empty()

# 13. 스프라이트 그룹 생성 및 초기 게임 설정
all_sprites = pygame.sprite.Group()
enemies = pygame.sprite.Group(); bombs = pygame.sprite.Group(); lasers = pygame.sprite.Group()
player = Player()
all_sprites.add(player)
reset_game() 

wave_warning_end_time = 0; wave_in_progress = False; current_wave_event = ""; wave_laser_to_spawn = []

# 14. 게임 루프
running = True
while running:
    current_time = pygame.time.get_ticks()
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE): running = False
        if game_over and event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE: reset_game()

    if not game_over:
        elapsed_time = current_time - start_time
        
        is_wave_active = wave_in_progress or bool(current_wave_event) or bool(wave_enemies_to_spawn) or bool(wave_laser_to_spawn)

        if current_time - last_wave_time >= WAVE_INTERVAL:
            if not wave_in_progress: start_wave_warning(); wave_in_progress = True
        
        if wave_in_progress and current_time >= wave_warning_end_time:
            current_wave_event = start_wave_event(current_enemy_speed)
            last_wave_time = current_time 
            wave_in_progress = False

        if current_time - last_difficulty_increase_time > DIFFICULTY_INCREASE_INTERVAL:
            current_enemy_speed += 0.3; enemy_spawn_rate = max(200, enemy_spawn_rate - 50)
            last_difficulty_increase_time = current_time

        if not is_wave_active and current_time - last_enemy_time > enemy_spawn_rate and not wave_enemies_to_spawn:
            spawn_roll = random.random()
            if spawn_roll < 0.70: new_enemy = Enemy(current_enemy_speed, 'normal') 
            elif spawn_roll < 0.85: new_enemy = Enemy(current_enemy_speed * 0.7, 'homer')
            else: new_enemy = Enemy(current_enemy_speed * 1.8, 'sniper')
                
            all_sprites.add(new_enemy); enemies.add(new_enemy); last_enemy_time = current_time
            
        if wave_enemies_to_spawn and wave_index < len(wave_enemies_to_spawn) and current_time - wave_start_time >= wave_enemies_to_spawn[wave_index]['time']:
            spawn_info = wave_enemies_to_spawn[wave_index]
            enemy_type = spawn_info['type']
            
            if enemy_type == 'centershot':
                angle = spawn_info['angle']
                # Center Shot은 angle과 target_pos(플레이어의 당시 위치)를 모두 전달해야 함 (Enemy 생성자 수정)
                new_enemy = Enemy(CENTER_SHOT_SPEED, 'centershot', angle, player.rect.center) 
                
            elif enemy_type == 'normal': # spiral wave
                angle = spawn_info['angle']
                speed_mult = spawn_info['speed_mult']
                new_enemy = Enemy(current_enemy_speed * speed_mult, enemy_type, angle) 
                
            all_sprites.add(new_enemy); enemies.add(new_enemy)
            wave_index += 1
            if wave_index >= len(wave_enemies_to_spawn): wave_enemies_to_spawn = []; current_wave_event = "" 

        if wave_laser_to_spawn and wave_index < len(wave_laser_to_spawn) and current_time - wave_start_time >= wave_laser_to_spawn[wave_index]['time']:
            angle = wave_laser_to_spawn[wave_index]['angle']
            new_laser = Laser(angle, LASER_WARNING_DURATION, LASER_DURATION)
            lasers.add(new_laser)
            wave_index += 1
            if wave_index >= len(wave_laser_to_spawn): wave_laser_to_spawn = []; current_wave_event = ""

        all_sprites.update(); lasers.update()
        
        bombs.empty()
        for sprite in enemies: 
            if sprite.enemy_type == 'bomb': bombs.add(sprite)
                
        if current_wave_event == "BOMB DROP!" and not bombs: current_wave_event = ""
        if current_wave_event == "LASER STRIKE!" and not lasers and not wave_laser_to_spawn: current_wave_event = ""
        if current_wave_event == "CENTER SHOT!" and not wave_enemies_to_spawn and not any(e.enemy_type == 'centershot' for e in enemies): current_wave_event = ""

        hits = pygame.sprite.spritecollide(player, enemies, False, pygame.sprite.collide_circle)
        if hits:
            # centershot도 일반 Enemy로 처리
            if any(h.enemy_type != 'bomb' or h.exploded for h in hits): game_over = True
            
        if check_bomb_collision(player, bombs): game_over = True
        if check_laser_collision(player, lasers): game_over = True

        if game_over:
            final_time = elapsed_time / 1000; score = int(final_time * SCORE_PER_SECOND)

        score = int(elapsed_time / 1000 * SCORE_PER_SECOND)

    # 20. 그리기
    screen.fill(BLACK)
    pygame.draw.circle(screen, DARK_GRAY, PLAY_AREA_CENTER, PLAY_AREA_RADIUS, 1) 
    
    # 📌 Center Shot 궤적 그리기
    for enemy in enemies:
        if enemy.enemy_type == 'centershot' and enemy.is_aiming:
            # 궤적을 그립니다.
            start_pos = enemy.rect.center
            # 총알의 목표는 플레이 영역의 중앙(PLAY_AREA_CENTER)이므로, 
            # 이를 기준으로 궤적을 화면 끝까지 연장해서 그릴 수 있습니다.
            
            # 발사 방향 (enemy.vel_x, enemy.vel_y를 이용해 계산)
            angle = math.atan2(enemy.vel_y, enemy.vel_x)
            
            # 궤적을 화면 끝까지 연장
            line_end_x = start_pos[0] + CENTER_SHOT_OUTER_RADIUS * math.cos(angle)
            line_end_y = start_pos[1] + CENTER_SHOT_OUTER_RADIUS * math.sin(angle)
            
            # 깜박임 효과
            if (current_time // 100) % 2 == 0:
                 pygame.draw.line(screen, AIM_COLOR, start_pos, (line_end_x, line_end_y), 2)
            
    # 스나이퍼 조준선 그리기 (유지)
    for enemy in enemies:
        if enemy.enemy_type == 'sniper' and not enemy.is_moving:
            if enemy.target_pos:
                pygame.draw.line(screen, LIGHT_GRAY, enemy.rect.center, enemy.target_pos, 1) 
    
    # 레이저 그리기 (유지)
    for laser in lasers:
        laser.draw(screen)

    for bomb in bombs:
        if not bomb.exploded and hasattr(bomb, 'spawn_time'): 
            time_left = bomb.countdown - (current_time - bomb.spawn_time)
            if time_left > 0 and (current_time // 500) % 2 == 0: 
                pygame.draw.circle(screen, (255, 0, 0), bomb.rect.center, bomb.explosion_radius, 3) 
            
    all_sprites.draw(screen)
    
    draw_text(screen, f"Score: {score}", 24, SCREEN_WIDTH - 80, 20)
    draw_text(screen, f"Time: {(current_time - start_time) / 1000:.1f}s", 24, 80, 20)
    
    if wave_in_progress:
        draw_text(screen, "WAVE IMMINENT!", 60, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, ORANGE)
    elif current_wave_event:
        draw_text(screen, current_wave_event, 48, SCREEN_WIDTH // 2, 40, YELLOW)

    # 21. 게임 오버 화면 (유지)
    if game_over:
        draw_text(screen, "GAME OVER", 64, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50, RED)
        draw_text(screen, f"Final Score: {score}", 36, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 10)
        draw_text(screen, "Press SPACE to Restart", 24, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50)

    # 22. 화면 업데이트
    pygame.display.flip()
    
    clock.tick(60)

pygame.quit()