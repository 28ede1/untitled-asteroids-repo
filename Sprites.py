from raylib import KEY_SPACE, KEY_RIGHT, KEY_LEFT, KEY_DOWN, KEY_UP, WHITE, YELLOW, RED
from pyray import get_frame_time, draw_texture_pro, Vector2, Rectangle, draw_text_ex, draw_texture_v, set_sound_volume, play_sound, is_key_down, is_key_pressed
from Settings import SCALE_FACTOR, ADJUSTED_HEIGHT, ADJUSTED_WIDTH, PLAYER_SPEED, LASER_SPEED, OXYGEN_DEPLETION_RATE, POINTS_FONT_SIZE, OXYGEN_FONT_SIZE, FONT_SIZE
from MyTimer import Timer
from random import randint
from Assets import game_assets

class Sprite2D:
    """
    represents a 2D sprite, which could be either moving or stationary.

    Attributes:
    pos: Position, represented by a Vector2 object with x and y specifications
    speed: Speed, given by an integer
    size: Size, represented represented by a Vector2 object with x and y specifications
    direction: Direction, represented by a Vector2 object with x and y specifications
    texture: Texture, represented by a Texture2D object
    """

    def __init__(self, pos, speed, size, direction, texture):
        self._pos = pos
        self._speed = speed
        self._size = size
        self._direction = direction
        self._sprite_texture = texture

    def get_position(self):
        """Returns the current position of the sprite."""
        return self._pos

    def get_speed(self):
        """Returns the current speed of the sprite."""
        return self._speed

    def get_size(self):
        """Returns the current size of the sprite."""
        return self._size

    def get_direction(self):
        """Returns the current direction of the sprite."""
        return self._direction

    def get_texture(self):
        """Returns the current texture of the sprite."""
        return self._sprite_texture

    def update_pos(self):
        """
        Updates the position of the sprite each frame based on its direction and speed.
        Uses deltaTime to ensure consistent movement regardless of frame rate.
        """
        deltatime = (
            get_frame_time()
        )  # deltatime (time passed since last frame), used to ensure consistent movement regardless of framerate
        self._pos.x += self._direction.x * self._speed * deltatime
        self._pos.y += self._direction.y * self._speed * deltatime

    def set_direction(self, direction):
        """Set sprite direction."""
        self._direction = direction

    def set_texture(self, texture):
        """Set sprite texture."""
        self._sprite_texture = texture

    def move(self, direction_vector=None):
        """
        Sets the new position sprite currently is at based on the direction.
        Continue moving in the same direction if one is not provided
        """
        if direction_vector:
            self.set_direction(direction_vector)
        self.update_pos()

    def draw_sprite(self, rotation, origin, tint):
        """
        Draws the sprite at a angle and pivot point specified with a display color
        """

        # The source_rect defines the portion of the texture to draw
        # The dest_rect defines where the sprite will be drawn on the screen
        source_rect = Rectangle(0, 0, self.get_texture().width, self.get_texture().height)
        dest_rect = Rectangle(self.get_position().x, self.get_position().y, self._size.x, self._size.y)

        draw_texture_pro(self.get_texture(), source_rect, dest_rect, origin, rotation, tint)


class Spaceship(Sprite2D):
    """
    Spaceship controlled by the player. Handles movement, shooting, UI (current health, ammo, points),
    and interactions with game objects (e.g., taking damage from asteroids, collecting power-ups).
    """

    def __init__(
        self,
        texture=game_assets.get_asset_texture("green_ship.png"),
        pos=Vector2(ADJUSTED_WIDTH / 2 - 50, ADJUSTED_HEIGHT / 2),
        speed=PLAYER_SPEED,
        size=Vector2(112, 75),
        direction=Vector2(),
    ):
        super().__init__(pos, speed, size, direction, texture)
        self._laser_projectiles = []  # list of laser objects fired
        self._health_display = []  # list of heart sprites for HP UI
        self._max_health = 9  # max hp used to fill health bar
        self._current_health = 9  # current hp level
        self.generate_health()  # fill self._health_display for HP UI
        self._ammo_display = []  # List of ammo sprites for Ammo UI
        self._current_ammo = 6  # current ammo
        self._max_ammo = 6  # max ammo to fill self._ammo_display
        self.generate_ammo()  # fill self._current_ammo bar for ammo UI
        self._oxygen_meter = OxygenMeter(game_assets.get_asset_font("slkscreb.ttf"))  # Oxygen meter UI
        self._score_tracker = Points(game_assets.get_asset_font("slkscreb.ttf"))  # Points UI
        self._is_frozen = False
        self._unfreeze_player_timer = Timer(5, False, False, self.unfreeze_player)  # Timer used to unfreeze player

    def freeze_player(self):
        """
        Freezes the player temporarily, reducing movement speed and starting a timer to unfreeze.
        Plays a sound when freezing.
        """

        if not self._is_frozen:
            # Temporarily reduce speed
            self._speed = 200
            self._is_frozen = True
            self._unfreeze_player_timer.activate()
            freeze = game_assets.get_asset_sound("freeze_sfx.ogg")
            set_sound_volume(freeze, 0.2)
            play_sound(freeze)

    def unfreeze_player(self):
        """Restores the player's speed to its normal value and unfreezes them."""
        if self._is_frozen:
            self._speed = PLAYER_SPEED
            self._is_frozen = False

    def reset_player(self):
        """
        Resets the player's state, including health, ammo, oxygen, and position.
        """
        self._laser_projectiles.clear()
        self._health_display.clear()
        self._current_health = 9
        self.generate_health()
        self._ammo_display.clear()
        self._current_ammo = 6
        self._max_ammo = 6
        self.generate_ammo()
        self._oxygen_meter.reset_oxygen()
        self._score_tracker.reset_points()
        self._pos = Vector2(ADJUSTED_WIDTH / 2 - 50, ADJUSTED_HEIGHT / 2)
        self._is_frozen = False
        self._speed = PLAYER_SPEED

    def get_current_health(self):
        """Returns the current health of the spaceship."""
        return self._current_health

    def get_current_ammo(self):
        """Returns the current ammo count of the spaceship."""
        return self._current_ammo

    def get_lasers(self):
        """Returns the list of lasers fired by the spaceship."""
        return self._laser_projectiles

    def generate_health(self):
        """
        Generates health UI by creating heart sprites for each health point and adding them to the health display list.
        """
        sprite_offset = 0  # offset to help position heart sprites next to each other in the UI
        for i in range(self.get_current_health()):
            # create a Heart Sprite and add it to the health_display list to be draw later
            current_heart = HP(Vector2((50 + sprite_offset) * SCALE_FACTOR, 737 * SCALE_FACTOR))
            self._health_display += [current_heart]
            # readjust offset each time based on the hearts size
            sprite_offset += (current_heart.get_size().x + 20) * SCALE_FACTOR

    def display_hp(self):
        """
        Displays the health UI (hearts) for the spaceship.
        """
        for heart in self._health_display:
            heart.draw_heart()

    def take_damage(self):
        """
        Handles the spaceship taking damage by reducing health and updating the health UI.
        """
        if self.get_current_health() > 0:
            # Switch the right most heart in the UI to be empty sprite texture
            self._health_display[self.get_current_health() - 1].switch_heart_texture(True)
            self._current_health -= 1
        else:
            # Switch the left most heart in the UI to be empty sprite texture
            self._health_display[self.get_current_health()].switch_heart_texture(True)

    def increase_health(self):
        """
        Increases the spaceship's health by 1 and updates the health UI.
        """
        if self._current_health < self._max_health:
            # Switch the right most heart in the UI to filled heart sprite texture
            self._health_display[self.get_current_health()].switch_heart_texture(False)
            self._current_health += 1
        else:
            # Switch the left most heart in the UI to filled heart sprite texture
            self._health_display[self.get_current_health() - 1].switch_heart_texture(False)

    def generate_ammo(self):
        """
        Generates the ammo UI by creating ammo sprites for each ammo and adding them to the ammo display list.
        """
        # reset the previous ammo ui display
        self._ammo_display.clear()
        # use the offset to position ammo in the UI next to each other
        sprite_offset = 0
        for i in range(self._current_ammo):
            # create a ammo Sprite and add it to the ammo_display list to be draw later
            current_ammo = Ammo(Vector2((60 * SCALE_FACTOR) + sprite_offset, 600 * SCALE_FACTOR))
            self._ammo_display += [current_ammo]
            sprite_offset += current_ammo.get_size().x

    def increase_ammo(self):
        """
        Increases the spaceship's ammo by 1 and updates the ammo UI.
        """
        if self.get_current_ammo() < self._max_ammo:
            self._current_ammo += 1
            self.generate_ammo()

    def remove_ammo(self):
        """
        Removes one ammo from the spaceship's ammo count and updates the ammo UI.
        """
        if self._current_ammo > 0:
            self._ammo_display.remove(self._ammo_display[-1])
            self._current_ammo -= 1
        else:
            self._ammo_display.remove(self._ammo_display[-1])

    def display_ammo(self):
        """
        Displays the ammo UI (ammo sprites) for the spaceship.
        """
        for ammo in self._ammo_display:
            ammo.draw_laser_ammo()

    def get_oxygen_meter(self):
        """Returns the oxygen meter UI for the spaceship."""
        return self._oxygen_meter

    def drain_spaceship_oxygen(self):
        """
        Starts depleting the spaceship's oxygen and updates the oxygen meter.
        """
        self.get_oxygen_meter().run_oxygen_depletion_clock()

    def get_player_points(self):
        """Returns the points tracker for the spaceship."""
        return self._score_tracker

    def draw_player_points(self):
        """
        Draws the player's points and multiplier on the screen.
        """
        self.get_player_points().draw_points()
        self.get_player_points().draw_multiplier()

    def check_window_boundaries(self):
        """
        Checks if the spaceship is within the window boundaries.
        If the spaceship goes out of bounds, it is repositioned to stay within the screen.
        """
        x_margin = self.get_texture().width
        y_margin = self.get_texture().height
        if self.get_position().x < 0:  # Left edge
            self._pos.x = 0
        elif self.get_position().x + x_margin > ADJUSTED_WIDTH:  # Right edge
            self._pos.x = ADJUSTED_WIDTH - x_margin
        if self.get_position().y < 0:  # Top edge
            self._pos.y = 0
        elif self.get_position().y + y_margin > ADJUSTED_HEIGHT:  # Bottom edge
            self._pos.y = ADJUSTED_HEIGHT - y_margin

    def play_laser_sfx(self):
        """
        Handles playing the shooting laser sfx
        """
        beam = game_assets.get_asset_sound("laser.ogg")
        set_sound_volume(beam, 0.5)
        play_sound(beam)

    def update_lasers(self):
        """
        Handles updating the positions of the lasers that were shot as 
        as removing those outside the window borders.
        """
        for laser in self.get_lasers()[:]:
            laser.move(laser.get_direction())

            if laser.get_position().y < 0:
                self._laser_projectiles.remove(laser)

    def draw_lasers(self):
        """
        Draws the lasers
        """
        for laser in self.get_lasers():
            laser.draw_sprite(0, Vector2(), WHITE)

    def handle_shooting_input(self):
        """
        Return whether space bar was pressed
        """
        return is_key_pressed(KEY_SPACE)

    def shoot_laser(self):
        """
        Creates a laser object to display on the screen if there is ammo remaining
        """
        if self._current_ammo <= 0:
            return False

        if len(self.get_lasers()) >= 10:
            return False

        laser_align_pos = Vector2(
            self.get_position().x + self.get_texture().width / 2 - 3,
            self.get_position().y - 30
        )

        current_laser = Laser(laser_align_pos)

        self._laser_projectiles.append(current_laser)
        self.remove_ammo()

        return True

    def shoot_laser(self):
        """
        Handles the laser shooting mechanics. The laser is fired when the spacebar is pressed, and ammo is deducted.
        Plays a laser sound effect and adds lasers to the projectiles list.
        """
        if is_key_pressed(KEY_SPACE) and len(self.get_lasers()) < 10:
            if self._current_ammo > 0:
                beam = game_assets.get_asset_sound("laser.ogg")
                set_sound_volume(beam, 0.5)
                play_sound(beam)
                # create a laser object aligned with the position of the player
                laser_align_pos = Vector2(self.get_position().x + self.get_texture().width / 2 - 3, self.get_position().y - 30)
                current_laser = Laser(laser_align_pos)
                self._laser_projectiles += [current_laser]  # laser is added to the current list of lasers on screen
                self.remove_ammo()  # ammo is removed from the UI

        # update the position of each laser on the screen and remove them as they go off screen
        for laser in self.get_lasers()[:]:
            laser.move(laser.get_direction())
            laser.draw_sprite(0, Vector2(0, 0), WHITE)
            if laser.get_position().y < 0:
                self._laser_projectiles.remove(laser)

    def handle_input(self):
        """
        Return a vector object reflecting players current direction based on arrow key inputs
        """
        dx = int(is_key_down(KEY_RIGHT)) - int(is_key_down(KEY_LEFT))
        dy = int(is_key_down(KEY_DOWN)) - int(is_key_down(KEY_UP))
        return Vector2(dx, dy)
    
    def draw_spaceship(self):
        """
        Draw spaceship sprite. Draw with a blue tint if the spaceship is frozen.
        """
        if self._is_frozen:
            tint = (102, 191, 255, 255)
        else:
            tint = WHITE
        self.draw_sprite(0, Vector2(), tint)

    def update_frozen_status(self):
        """
        Update freeze phase timer.
        """
        if self._is_frozen:
            self._unfreeze_player_timer.update()

    def draw_player_ui(self):
        """
        Draw heart container, player_points, ammo, and oxygen level ui on screen
        """
        self.display_hp()
        self.draw_player_points()
        self.display_ammo()
        self.get_oxygen_meter().draw_oxygen_level()

    def initialize_player_mechanics(self):
        """
        Initializes player mechanics such as movement, shooting, and UI updates (health, ammo, points).
        Updates the spaceship's position and handles frozen state.
        """

        direction = self.handle_input()
        self.move(direction)

        # prevent spaceship from going off screen
        self.check_window_boundaries()

        self.draw_spaceship()

        self.update_frozen_status()

        # enables laser shooting

        if self.handle_shooting_input():
            if self.shoot_laser():
                self.play_laser_sfx()

        self.update_lasers()
        self.draw_lasers()

        # enables draining oxygen as well as displaying player information on the screen

        self.drain_spaceship_oxygen()
        self.draw_player_ui()


class Laser(Sprite2D):
    """
    Represents a laser shot by the player.
    """

    def __init__(
        self,
        pos=Vector2(0, 0),
        speed=LASER_SPEED,
        size=Vector2(9, 54),
        direction=Vector2(0, -1),
        texture=game_assets.get_asset_texture("green_laser.png"),
    ):
        super().__init__(pos, speed, size, direction, texture)


class Asteroid(Sprite2D):
    """
    Represents an asteroid in the game, which moves and rotates dynamically
    """

    def __init__(self, pos, speed, direction, size=Vector2(101, 84), texture=game_assets.get_asset_texture("meteor.png")):
        super().__init__(pos, speed, size, direction, texture)
        # each asteroid starts with a different rotation
        self._rotation = randint(0, 90)

    def dynamically_rotate(self):
        """
        Rotates the asteroid dynamically at a constant speed, independent of the frame rate.
        This ensures smooth rotation at the same speed regardless of the game's frame rate.
        """
        dt = get_frame_time()
        rotation_speed = 100
        if self._rotation > 360:
            self._rotation -= 360
        else:
            self._rotation += dt * rotation_speed

    def get_rotation(self):
        """Returns the current rotation of the asteroid."""
        return self._rotation
    
    def draw_asteroid(self):
        """
        Draws an asteroid. Asteroids spin as they travel, so their origin parameter is set 
        the origin to the asteroid's center so it spins around its center rather than its top-left corner.
        """
        asteroid_center = Vector2( self._size.x / 2, self._size.y / 2 )
        self.draw_sprite(self._rotation, asteroid_center, WHITE)


class O2_PowerUP(Sprite2D):
    """
    Represents an Oxygen Power-Up that replenishes the player's oxygen level.
    O2_PowerUps are sprites that change their appearance depending on whether or not they are unlocked
    """

    def __init__(
        self, pos, speed, direction, size=Vector2(65, 65), texture=game_assets.get_asset_texture("water_tank.png"), is_locked=True
    ):
        super().__init__(pos, speed, size, direction, texture)
        self._is_locked = is_locked

    def change_lock_status(self, update_bool):
        if update_bool:
            self._is_locked = True
            self._sprite_texture = game_assets.get_asset_texture("water_tank.png")
        else:
            self._is_locked = False
            self._sprite_texture = game_assets.get_asset_texture("water.png")

    def get_lock_status(self):
        """
        Changes the lock status of the O2 power-up and updates its texture based on whether it is locked or unlocked.
        """
        return self._is_locked


class Ammo_PowerUP(Sprite2D):
    """Represents an ammo power-up that replenishes the player's ammo."""

    def __init__(self, pos, speed, direction, size=Vector2(65, 65), texture=game_assets.get_asset_texture("laser_powerup.png")):
        super().__init__(pos, speed, size, direction, texture)


class HeartCapsule_PowerUP(Sprite2D):
    """Represents a heart capsule power-up that restores the player's health."""

    def __init__(self, pos, speed, direction, size=Vector2(65, 65), texture=game_assets.get_asset_texture("health_power_up.png")):
        super().__init__(pos, speed, size, direction, texture)


class Treasure(Sprite2D):
    """Represents a treasure (typically a diamond) that can be collected by the player."""

    def __init__(self, pos, speed, direction, size=Vector2(61, 63), texture=game_assets.get_asset_texture("diamond.png")):
        super().__init__(pos, speed, size, direction, texture)


class Clock(Sprite2D):
    """Represents a clock that tracks the time in the game."""

    def __init__(self, font, texture=None, pos=Vector2(ADJUSTED_WIDTH / 2 - 37, 0), speed=0, size=Vector2(0, 0), direction=Vector2()):
        super().__init__(pos, speed, size, direction, texture)
        self._current_time = 0  # time to be displayed on screen
        self._time = Timer(1, True, False, self.count_up)  # timer used to count up
        self._font = font

    def reset_time(self):
        """Resets the clock to 0 and restarts the timer."""
        self._current_time = 0
        self._time = Timer(1, True, False, self.count_up)

    def get_current_time(self):
        """Returns the current time displayed on the clock."""
        return self._current_time

    def count_up(self):
        """Increments the current time by 1 every second."""
        self._current_time += 1

    def draw_time(self):
        """
        Draws the current time on the screen, adjusting the position based on the number of digits.
        """
        pos_offset = 0
        if self.get_current_time() > 99:
            pos_offset = 85
        elif self.get_current_time() > 9 and self.get_current_time() <= 99:
            pos_offset = 50
        draw_text_ex(
            self._font,
            str(self.get_current_time()),
            Vector2((self.get_position().x - pos_offset - 80) * SCALE_FACTOR, self.get_position().y * SCALE_FACTOR),
            FONT_SIZE * SCALE_FACTOR - 30,
            10.0,
            WHITE,
        )

    def run_clock(self):
        """Starts the game clock and updates the time display."""
        self._time.active = True
        self._time.update()


class OxygenMeter(Sprite2D):
    """
    Represents the player's oxygen meter, which depletes over time and can be replenished.
    """

    def __init__(self, font, texture=None, pos=Vector2(50, 600 * SCALE_FACTOR), speed=0, size=Vector2(), direction=Vector2()):
        
        super().__init__(pos, speed, size, direction, texture)
        # oxygen level to be drawn on the screen
        self._current_oxygen_level = 100
        # timer to deplete oxygen over time
        self._oxygen_clock = Timer(OXYGEN_DEPLETION_RATE, True, False, self.deplete_oxygen)
        self._font = font

    def reset_oxygen(self):
        """
        Resets the oxygen meter to full oxygen (100) and restarts the depletion timer.
        """
        self._current_oxygen_level = 100
        self._oxygen_clock = Timer(OXYGEN_DEPLETION_RATE, True, False, self.deplete_oxygen)

    def get_current_oxygen_level(self):
        """Returns the current oxygen level of the player."""
        return self._current_oxygen_level

    def draw_oxygen_level(self):
        """Draws the current oxygen level on the screen, changing the color based on the level."""
        if self.get_current_oxygen_level() >= 65:
            color = WHITE
        elif self.get_current_oxygen_level() >= 35:
            color = YELLOW
        elif self.get_current_oxygen_level() < 35:
            color = RED
        draw_text_ex(self._font, str(self.get_current_oxygen_level()), Vector2(self.get_position().x * SCALE_FACTOR, 
                self.get_position().y * SCALE_FACTOR), OXYGEN_FONT_SIZE * SCALE_FACTOR, 10, color)

    def deplete_oxygen(self):
        """Depletes the oxygen level by 5 units over time, until it reaches 0."""
        if self.get_current_oxygen_level() > 0:
            self._current_oxygen_level -= 5

    def increase_oxygen(self):
        """Increases the oxygen level by 30 units, but caps it at 100."""
        if self.get_current_oxygen_level() >= 70 and self.get_current_oxygen_level() <= 100:
            self._current_oxygen_level = 100
        else:
            self._current_oxygen_level += 30

    def run_oxygen_depletion_clock(self):
        """Starts the oxygen depletion timer and updates the oxygen level display."""
        self._oxygen_clock.active = True
        self._oxygen_clock.update()

class Points(Sprite2D):
    """
    Represents the player's points system, including the current points and score multiplier.
    """

    def __init__(self, font, texture=None, pos=Vector2(50, 50), speed=0, size=Vector2(), direction=Vector2()):
        super().__init__(pos, speed, size, direction, texture)
        self._current_points = 0
        self._font = font
        self._multiplier = 1

    def reset_points(self):
        """
        Resets the points and multiplier to their initial values.
        """
        self._current_points = 0
        self._multiplier = 1

    def get_multiplier(self):
        """Get the multiplier."""
        return self._multiplier

    def reset_multiplier(self):
        """Reset the point multiplier."""
        self._multiplier = 1

    def increase_multiplier(self, factor):
        """
        Increases the score multiplier by the given factor while ensuring it doesn't exceed 3.
        """
        if self.get_multiplier() < 3:
            self._multiplier += factor
            if self._multiplier > 3:
                self._multiplier = 3  # Ensure the multiplier doesn't exceed 3
            self._multiplier = round(self._multiplier, 1)

    def get_current_points(self):
        """Returns the current points of the player."""
        return self._current_points

    def draw_points(self):
        """Draws the current points on the screen."""
        draw_text_ex(self._font, "score:" + str(self.get_current_points()), Vector2(self.get_position().x * SCALE_FACTOR
            , self.get_position().y * SCALE_FACTOR), POINTS_FONT_SIZE * SCALE_FACTOR, 8.0, (253, 249, 0, 255))

    def draw_multiplier(self):
        """Draws the current multiplier on the screen if it's greater than 1."""
        if self.get_multiplier() > 1:
            draw_text_ex(self._font, str(self._multiplier) + "x", Vector2(50 * SCALE_FACTOR, 90 * SCALE_FACTOR), POINTS_FONT_SIZE - 5 * SCALE_FACTOR, 8.0, WHITE)

    def decrease_points(self, amt):
        """Decreases the current points by the given amount."""
        if amt >= self._current_points:
            self._current_points = 0
        self._current_points -= amt

    def increase_points(self, amt):
        """Increases the current points by the given amount, factoring in the current multiplier."""
        self._current_points += int(amt * self._multiplier)


class Star(Sprite2D):
    """Represents a star that grows and shrinks over time."""

    def __init__(self, texture, pos, speed, size, direction):
        super().__init__(pos, speed, size, direction, texture)
        self._size_variation = randint(0, 12)
        # initializes a random starting size for each star
        self._size = Vector2(size.x + self._size_variation, size.y + self._size_variation)
        self._min_size = size.x
        self._max_size = size.x * 1.8  # maximum size for each star to increase
        # used to dynamically grow and shrink star over time based on whether it has reached the max size/min size
        self._continue_increasing = True
        self._sprite_texture = texture

    def proportionally_increase_size(self, size_factor):
        """
        Increases the size of the star proportionally based on the given factor.
        """
        self._size.x += size_factor
        self._size.y += size_factor

    def dynamically_grow(self):
        """
        Makes the star grow or shrink over time, alternating between increasing and decreasing its size.
        The size of the star fluctuates within a range between _min_size and _max_size.
        The growth is seamless.
        """
        dt = get_frame_time()
        growth_speed = 12

        # If the star is still increasing in size and hasn't reached its max size, grow it
        if self._continue_increasing and (self.get_size().x) < self._max_size:
            self.proportionally_increase_size(dt * growth_speed)
        # If the star has reached the max size, stop increasing and start decreasing
        elif self.get_size().x >= self._max_size:
            self._continue_increasing = False
            self.proportionally_increase_size(-dt * growth_speed)
        # If the star has started shrinking and hasn't reached the min size, shrink it
        elif not self._continue_increasing and (self.get_size().x) > self._min_size:
            self.proportionally_increase_size(-dt * growth_speed)
        # If the star has reached the minimum size, reverse the shrinking and start growing again
        else:
            self._continue_increasing = True
            self.proportionally_increase_size(dt * growth_speed)


class HP(Sprite2D):
    """
    Represents a health container (heart) in the game.
    This can either be full or empty,
    and the texture can change based on the state.
    """

    def __init__(
        self,
        pos,
        speed=0,
        direction=Vector2(),
        size=Vector2(15 * SCALE_FACTOR, 45 * SCALE_FACTOR),
        texture=game_assets.get_asset_texture("heart_container.png"),
        is_empty=False,
    ):
        super().__init__(pos, speed, size, direction, texture)
        self._is_empty = is_empty

    def draw_heart(self):
        """
        Draws the heart container on the screen using the current texture.
        """
        draw_texture_v(self.get_texture(), self.get_position(), WHITE)

    def switch_heart_texture(self, update_bool):
        """
        Switches the texture of the heart container based on whether it is empty or not.
        """
        if update_bool:
            self._is_empty = True
            self._sprite_texture = game_assets.get_asset_texture("empty_heart_container.png")
        else:
            self._sprite_texture = game_assets.get_asset_texture("heart_container.png")
            self._is_empty = False


class Ammo(Sprite2D):
    """Represents a laser ammo item in the game."""

    def __init__(
        self, pos, speed=0, direction=Vector2(), size=Vector2(15 * SCALE_FACTOR, 40 * SCALE_FACTOR), texture=game_assets.get_asset_texture("green_laser.png")
    ):
        super().__init__(pos, speed, size, direction, texture)

    def draw_laser_ammo(self):
        """Draws the laser ammo on the screen."""
        draw_texture_v(self.get_texture(), self.get_position(), WHITE)
