import Sprites
import Assets
import WeatherApi
import GameSaver
import GameMenu
import random
import GameInputBox
import MyTimer
import Settings
import raylib
import pyray
import WeatherApiFake
import GameServer
import socket
import ipaddress
import PlayerClient

class SpaceGame:
    """
    SpaceGame() handles game mechanics. It manages game states, difficulty progression,
    spawning/despawning of asteroids/treasure/powerups, music, and weather-based mechanics.
    The game's difficulty get's increasingly difficult as the game runs; SpaceGame()
    uses an API to adapt difficulty based on temperature and wind speed data of
    irl locations. Colder temperatures spawn more icy asteroids, hotter temperatures spawn
    fiery ones.
    """

    def __init__(self):

        # Creates the outerspace game background
        self._stars_list = []
        self.make_stars()

        # Weather-based difficulty parameters
        previous_save = GameSaver.load_gamesave_file()
        self._game_temperature_custom = previous_save["Location temperature"]
        self._max_speed_range_custom = previous_save["Location wind speed range"]
        self._location_custom = previous_save["Location"]

        # Default difficulty parameters as a failsafe
        # Based on the location, there is a default speed rand to use
        # Save the max speed list copy in order to prevent reference errors
        self._max_speed_range_default = self._max_speed_range_custom[:]
        self._game_temperature_default = self._game_temperature_custom
        self._location_default = self._location_custom

        # Progressive difficulty spawning and speed range difficulty cycles
        self._asteroid_spawning_level = 0
        self._asteroid_speed_level = 0
        self._asteroid_spawn_increase_timer = MyTimer.Timer(4, True, False, self.capped_asteroid_spawn_timer)
        self._asteroid_speed_increase_timer = MyTimer.Timer(10, True, False, self.capped_asteroid_speed_timer)

        # Game entity storage
        self._asteroids_list = []
        self._max_asteroids = 6
        self._power_ups = []  # list of powerup objects
        self._treasure = []  # list of treasure objects

        # Core game component objects
        self._player = Sprites.Spaceship()
        self._guest_player = None
        self._spectating = True

        # Track shooting requests already processed by the host
        # Clients can repeatedly send their total shot count so
        # this prevents a single key press from creating multiple lasers

        self._shots_processed = {
            "Host": 0,
            "Guest": 0
        }

        self._dead_players = {}

        self._game_clock = Sprites.Clock(Assets.game_assets.get_asset_font("slkscr.ttf"))
        self._menu = GameMenu.Menu()  # integrates menu system used by the game

        # Audio management
        self._game_music = Assets.game_assets.get_asset_music("game_music.ogg")
        pyray.set_music_volume(self._game_music, 0.4)
        self._is_music_playing = False

        # Temperature to asteroid type mapping - influences game dynamics based on real-world weather
        self._temperature_to_asteroid_chance = {
            (-float("inf"), 5): {"normal": 0, "icy": 100, "fiery": 0},
            (6, 14): {"normal": 20, "icy": 80, "fiery": 0},
            (15, 23): {"normal": 40, "icy": 60, "fiery": 0},
            (24, 32): {"normal": 45, "icy": 55, "fiery": 0},
            (33, 40): {"normal": 60, "icy": 40, "fiery": 0},
            (41, 50): {"normal": 75, "icy": 25, "fiery": 0},
            (51, 60): {"normal": 70, "icy": 15, "fiery": 15},
            (61, 65): {"normal": 75, "icy": 10, "fiery": 15},
            (66, 70): {"normal": 65, "icy": 0, "fiery": 35},
            (71, 76): {"normal": 30, "icy": 0, "fiery": 70},
            (77, 81): {"normal": 20, "icy": 0, "fiery": 80},
            (82, 90): {"normal": 0, "icy": 0, "fiery": 100},
            (91, 200): {"normal": 0, "icy": 0, "fiery": 100},
        }

        # Used for random name generation for leaderboard entries
        self._char_string = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        # Input box positioned near difficulty button for location input
        self._user_input_box = GameInputBox.InputBox(
            pyray.Vector2(Settings.ADJUSTED_WIDTH / 2 - 240 * Settings.SCALE_FACTOR, 250 * Settings.SCALE_FACTOR), Assets.game_assets.get_asset_font("slkscr.ttf"), 
            30 * Settings.SCALE_FACTOR, 470 * Settings.SCALE_FACTOR, 60 * Settings.SCALE_FACTOR, 18, raylib.RED, raylib.WHITE, raylib.BLACK,
            "Enter Location"
        )

        # Game Screen Transitioning
        self._screens = {
            "main_menu": self.handle_main_menu,
            "death_menu": self.handle_death_menu,
            "leaderboard": self.handle_leaderboard_menu,
            "multiplayer": self.handle_multiplayer_menu,
            "options": self.handle_options_menu,
            "start_game": self.handle_start_game,
            "loading_screen": self.handle_loading_screen,
            "host_game": self.handle_host_game,
            "join_game": self.handle_join_game,
        }

        # client/server architecture instance variables

        self._server = None # server listening for requests
        self._gameserver = None # manages shared game state
        self._client = None # client that communicates with server

        self._player_name = None
        self._host_ip = None
        self._is_host = False
        self._player_count = 0

        self._ip_input_box = GameInputBox.InputBox(
            pyray.Vector2(
                Settings.ADJUSTED_WIDTH / 2 - 240 * Settings.SCALE_FACTOR,
                250 * Settings.SCALE_FACTOR
            ),
            Assets.game_assets.get_asset_font("slkscr.ttf"),
            30 * Settings.SCALE_FACTOR,
            470 * Settings.SCALE_FACTOR,
            60 * Settings.SCALE_FACTOR,
            15,
            raylib.RED,
            raylib.WHITE,
            raylib.BLACK,
            "Enter Host IP"
        )

        self._connection_message = ""

    def start_music(self):
        """Starts the game music if it's not already playing."""
        if not self._is_music_playing:
            pyray.play_music_stream(self._game_music)
            self._is_music_playing = True

    def stop_music(self):
        """Stops the game music if it's currently playing."""
        if self._is_music_playing:
            pyray.stop_music_stream(self._game_music)
            self._is_music_playing = False

    def play_game_over_sfx(self):
        """Play a game over jingle."""
        game_over = Assets.game_assets.get_asset_sound("game_over.ogg")
        pyray.set_sound_volume(game_over, 0.2)
        pyray.play_sound(game_over)
        self.stop_music()

    def play_damage_sfx(self):
        crash = Assets.game_assets.get_asset_sound("crash.ogg")
        pyray.set_sound_volume(crash, 0.2)
        pyray.play_sound(crash)

    def _play_treasure_collect_sfx(self):
        """
        Plays the treasure collection sound.
        """
        collect = Assets.game_assets.get_asset_sound("treasure_collect.ogg")
        pyray.set_sound_volume(collect, 0.2)
        pyray.play_sound(collect)

    def collect_item(self, item):
        """Helper function to handle power-up collection effects and audio."""
        self._power_ups.remove(item)

    def play_collection_sfx(self, collect_sfx):
        sound = Assets.game_assets.get_asset_sound(collect_sfx)
        pyray.set_sound_volume(sound, 0.5)
        pyray.play_sound(sound)
    
    def play_explosion_sfx(self):
        explosion = Assets.game_assets.get_asset_sound("explosion.ogg")
        pyray.set_sound_volume(explosion, 0.1)
        pyray.play_sound(explosion)

    def update_leaderboard_list(self):
        """Save player score and time lasted to leaderboard."""
        random_name = "".join(random.choices(self._char_string, k=4))
        score = self._player._score_tracker.get_current_points()
        time = self._game_clock.get_current_time()
        self.add_to_leaderboard_list(random_name, score, time)

    def add_to_leaderboard_list(self, random_name, score, time):
        """Append player data to leaderboard list appropriately."""
        if len(self._menu._leaderboard) < 5:
            self._menu._leaderboard.append((random_name, score, time))

        # Maintains a top-5 leaderboard based on score
        elif score >= self._menu._leaderboard[-1][1]:
            self._menu._leaderboard = self._menu._leaderboard[:-1]
            self._menu._leaderboard.append((random_name, score, time))

    def reset_background(self):
        """Reset the outerspace background."""
        self._stars_list.clear()
        self.make_stars()

    def reset_asteroids(self):
        """Clears the asteroids on screen and resets asteroid spawn cap."""
        self._asteroids_list.clear()
        self._max_asteroids = 6

    def reset_difficulty(self):
        """
        Reset the asteroid spawn and speed difficulty levels.
        Set the speed range diffcult to the base speed dependent on the location.
        """
        
        # Use a copy to prevent reference problems
        self._max_speed_range_custom = self._max_speed_range_default[:]
        self._asteroid_spawning_level = 0
        self._asteroid_speed_level = 0

        # Recalibrate the timing of spawn difficulty increase before the speed difficulty increase
        self._asteroid_spawn_increase_timer = MyTimer.Timer(4, True, False, self.capped_asteroid_spawn_timer)
        self._asteroid_speed_increase_timer = MyTimer.Timer(10, True, False, self.capped_asteroid_speed_timer)

    def clear_collectibles(self):
        """Clears all powerups and treasure objects."""
        self._power_ups.clear()
        self._treasure.clear()

    def set_to_death_screen(self):
        """Update menu state flags to set the screen to the death screen."""

        """
        Old system
        self._menu._in_death_menu = True
        self._menu._start_game = False
        """

        # pop the current state (which was start game)
        # push the death menu state
        self._menu._menu_state_stack.pop()
        self._menu._menu_state_stack.push("death_menu")

    def reset_game(self):
        """
        Resets the game state after player death, updates leaderboard,
        and returns to the death menu. Maintains a top-5 leaderboard
        based on score. Reset players data, clear all asteroids and collectibles that spawned,
        reset to the game's starting difficulty.
        """
        self.update_leaderboard_list()
        self.reset_background()
        self.reset_asteroids()
        self.reset_difficulty()
        self.clear_collectibles()
        self._player.reset_player()
        self.set_to_death_screen()
        self.play_game_over_sfx()
        self._game_clock.reset_time()

    def capped_asteroid_speed_timer(self):
        """
        Increases asteroid level over time up to a cap of 6 levels.
        Each level adds 70 speed units to both lower and upper bounds,
        creating a steady difficulty curve as the game progresses.
        """
        if self._asteroid_speed_level < 6:
            self._asteroid_speed_level += 1
            # Increase both min and max speed values by 70 units per level
            self._max_speed_range_custom[0] += 70
            self._max_speed_range_custom[1] += 70

    def capped_asteroid_spawn_timer(self):
        """
        Increases maximum asteroids level on screen over time up to a cap
        of 7 levels. Each level adds 2 more possible asteroids,
        gradually increasing game difficulty.
        """
        if self._asteroid_spawning_level < 7:
            self._asteroid_spawning_level += 1
            self._max_asteroids += 2

    def initiate_asteroid_spawning_mechanics(self):
        """
        Controls the difficulty progression system. First increases asteroid count,
        then transitions to increasing asteroid speed after count reaches maximum.
        This creates a two-phase difficulty curve.
        """
        # Only start increasing speed after max spawn level is reached
        if self._asteroid_spawning_level == 7:
            self._asteroid_speed_increase_timer.active = True
            self._asteroid_speed_increase_timer.update()
        else:
            self._asteroid_spawn_increase_timer.active = True
            self._asteroid_spawn_increase_timer.update()

    def make_stars(self):
        """Generates stars at random positions"""
        for i in range(50):
            random_star_pos = pyray.Vector2(random.randint(0, Settings.ADJUSTED_WIDTH), random.randint(0, Settings.ADJUSTED_HEIGHT))
            self._stars_list.append(
                Sprites.Star(Assets.game_assets.get_asset_texture("star.png"), random_star_pos, 0, pyray.Vector2(15, 15), pyray.Vector2(0, 0))
            )

    def draw_outer_space(self):
        """Manages the twinkling stars background effect."""
        for star in self._stars_list:
            star.dynamically_grow()
            star.move(pyray.Vector2(0, 0))
            star.draw_sprite(0, pyray.Vector2(0, 0), (255,255,255,255))

    def draw_treasure(self):
        """
        Draws a treasure object.
        """
        for treasure in self._treasure:
            treasure.draw_sprite(
                0, pyray.Vector2(), pyray.WHITE
            )

    def update_asteroids(self):
        """
        Spawns and manages asteroids with type probabilities determined
        by temperature. Different asteroid types imply unique behaviors:
        fiery (more damage), icy (freezing effect), and normal.
        Asteroids rotate as they move across screen
        """

        self.create_asteroids()
        for asteroid in self._asteroids_list[:]:
            asteroid.dynamically_rotate()
            asteroid.move()
        self.handle_asteroid_deletion()

    def draw_asteroids(self):
        """
        Draws asteroids on the screen.
        """
        for asteroid in self._asteroids_list:
            asteroid.draw_asteroid()

    def draw_power_ups(self):
        """
        Draws a power ups on screen
        """

        for power_up in self._power_ups:
            power_up.draw_sprite(0, pyray.Vector2(0, 0), (255,255,255,255))

    def create_treasure(self):
        """
        Adds treasure if there isn't already one on the screen.
        The treasure is selected with weighted randomness to favor common items.
        """
        treasure_variations = random.choice(
            [
                "diamond.png",
                "emerald.png",
                "emerald.png",
                "ruby.png",
                "iron.png",
                "iron.png",
                "iron.png",
                "iron.png",
                "emerald.png",
                "ruby.png",
                "iron.png",
            ]
        )
        treasure_speed = 200
        if len(self._treasure) < 1:
            random_treasure_pos = pyray.Vector2(random.randint(20, Settings.ADJUSTED_WIDTH - 60), random.randint(-4000, -1000))
            treasure_direction = pyray.Vector2(0, 1)
            treasure = Sprites.Treasure(random_treasure_pos, treasure_speed, treasure_direction)
            treasure.set_texture(Assets.game_assets.get_asset_texture(treasure_variations))
            treasure.texture_name = treasure_variations
            # Add to treasure list for spawning
            self._treasure += [treasure]

    def create_single_asteroid(self):
        """Creates a single asteroid to add to asteroid list."""
        random_asteroid_pos = pyray.Vector2(random.randint(-15, Settings.ADJUSTED_WIDTH + 30), random.randint(-100, -50))
        random_asteroid_speed = random.randint(self._max_speed_range_custom[0], self._max_speed_range_custom[1])
        random_asteroid_direction = pyray.Vector2(random.randint(-1, 1), 1)

        # Get asteroid_type distributions
        type_chances = self.determine_asteroids_temperature_chance()

        # Weighted selection of asteroid type
        asteroid_type = random.choices(
            ["normal", "icy", "fiery"], weights=[type_chances["normal"], type_chances["icy"], type_chances["fiery"]], k=1
        )[0]

        # Create asteroid based on determined type
        if asteroid_type == "fiery":
            current_asteroid = Sprites.Asteroid(
                random_asteroid_pos,
                random_asteroid_speed,
                random_asteroid_direction,
                pyray.Vector2(101, 84),
                Assets.game_assets.get_asset_texture("fiery_meteor.png"),
            )
        elif asteroid_type == "icy":
            current_asteroid = Sprites.Asteroid(
                random_asteroid_pos,
                random_asteroid_speed,
                random_asteroid_direction,
                pyray.Vector2(101, 84),
                Assets.game_assets.get_asset_texture("icy_meteor.png"),
            )
        else:
            current_asteroid = Sprites.Asteroid(random_asteroid_pos, random_asteroid_speed, random_asteroid_direction)

        current_asteroid.asteroid_type = asteroid_type
        self._asteroids_list += [current_asteroid]

    def create_asteroids(self):
        """
        Adds asteroid as long as max hasn't been reached yet.
        """
        if len(self._asteroids_list) < self._max_asteroids:
            self.create_single_asteroid()

    def create_power_up(self):
        """
        Adds a power-up to the game, ensuring that:
        - Only one power-up of each type is active at a time.
        - The power-up is selected based on weighted randomness (favoring more common items).
        - The selected power-up has its own spawn position and movement direction.
        Power-ups can be:
        - O2: Oxygen power-up, moves down from the top of the screen.
        - Ammo: Ammunition power-up, moves from left to right.
        - HP: Health power-up, moves from right to left.
        This method handles the creation and addition of a new power-up to the game.
        """
        select_pwrup = random.choice(["O2", "O2", "O2", "O2", "O2", "HP", "HP", "HP", "Ammo", "Ammo", "Ammo", "Ammo", "Ammo"])
        pwrup_speed = 300

        # Based on the powerup type, have a spawn rate, position and direction of movement, and class
        self._power_up_stats = {
            "O2": {
                "class": Sprites.O2_PowerUP,
                "rarity": 13,
                "pos": pyray.Vector2(random.randint(20, Settings.ADJUSTED_WIDTH - 60), random.randint(-1500, -500)),
                "direction": pyray.Vector2(0, 1),
            },
            "Ammo": {
                "class": Sprites.Ammo_PowerUP,
                "rarity": 4,
                "pos": pyray.Vector2(random.randint(-3000, -500), random.randint(20, Settings.ADJUSTED_HEIGHT - 60)),
                "direction": pyray.Vector2(1, 0),
            },
            "HP": {
                "class": Sprites.HeartCapsule_PowerUP,
                "rarity": 1,
                "pos": pyray.Vector2(random.randint(Settings.ADJUSTED_WIDTH, 3000), random.randint(20, Settings.ADJUSTED_HEIGHT - 60)),
                "direction": pyray.Vector2(-1, 0),
            },
        }

        # Ensure only one power-up of the selected type is on screen at a time
        if len(self._power_ups) < 1 and not any(
            isinstance(pwrup, self._power_up_stats[select_pwrup]["class"]) for pwrup in self._power_ups
        ):
            select_pwrup_stats = self._power_up_stats[select_pwrup]
            self._power_ups.append(
                select_pwrup_stats["class"](select_pwrup_stats["pos"], pwrup_speed, select_pwrup_stats["direction"])
            )

            self._power_ups[-1].powerup_type = select_pwrup

    def update_treasure(self):
        """
        Creates and manages the movement of treasure, deleting treasures that fall off screen
        """
        self.create_treasure()

        for treasure in self._treasure:
            treasure.move()

        self.handle_treasure_deletion()

    def handle_treasure_deletion(self):
        """
        Updates the position of each treasure as it falls and removes it if it falls off the screen.
        """
        for treasure in self._treasure[:]:
            # remove treasure objects as they exit the sides of the screens
            pos = treasure.get_position()
            if pos.y > Settings.ADJUSTED_HEIGHT:
                self._treasure.remove(treasure)

    def handle_asteroid_deletion(self):
        """
        Updates the position of each asteroid as it falls
        and removes it if it falls off the screen.
        """
        for asteroid in self._asteroids_list[:]:

            # Update asteroid position
            pos = asteroid.get_position()
            if pos.y > Settings.ADJUSTED_HEIGHT or (pos.x < -15 or pos.x > Settings.ADJUSTED_WIDTH + 30):
                self._asteroids_list.remove(asteroid)

    def update_power_ups(self):
        """
        Creates and manages the movement of power ups, deleting power ups
        that go off screen.
        """
        
        self.create_power_up()

        for power_up in self._power_ups:
            # each power up has a different movement pattern
            power_up.move(power_up.get_direction())
        
        self.handle_power_up_deletion()

    def handle_power_up_deletion(self):
        """
        Updates the position of each power differently based on type.
        remove powerup if it goes off the screen.
        """
        for power_up in self._power_ups[:]:
            pos = power_up.get_position()
            if isinstance(power_up, Sprites.O2_PowerUP):
                if pos.y > Settings.ADJUSTED_HEIGHT:
                    self._power_ups.remove(power_up)
            elif isinstance(power_up, Sprites.Ammo_PowerUP):
                if pos.x > Settings.ADJUSTED_WIDTH:
                    self._power_ups.remove(power_up)
            elif isinstance(power_up, Sprites.HeartCapsule_PowerUP):
                if pos.x < -15:
                    self._power_ups.remove(power_up)

    def determine_asteroids_temperature_chance(self):
        """
        Maps current temperature to asteroid type probabilities.
        Ries real-world weather data to gameplay, helping create
        varied difficulty based on chosen location. Returns
        the distribution for the game to use.
        """
        temperature = self._game_temperature_custom

        # Default distribution if no matching temperature range
        chances = {"normal": 33, "icy": 33, "fiery": 34}

        for temp_range in self._temperature_to_asteroid_chance:
            # Check if the temperature falls within any of the defined ranges and update the chances accordingly
            if temp_range[0] <= temperature <= temp_range[1]:
                chances = self._temperature_to_asteroid_chance[temp_range]
                break
        return chances

    def deal_player_damage(self, texture, player=None):
        """
        Damage player based on asteroid texture.
        Reset score multiplier for player.
        """

        if not player:
            player = self._player
        # Fiery meteors deal triple damage
        if texture == Assets.game_assets.get_asset_texture("fiery_meteor.png"):
            for i in range(3):
                player.take_damage()
            return "damage"

        # Icy meteors freeze player and deal single damage
        elif texture == Assets.game_assets.get_asset_texture("icy_meteor.png"):
            newly_frozen = player.freeze_player()

            player.take_damage()  

            if newly_frozen: 
                return "freeze"
            return None


        # Normal meteors deal double damage
        else:
            for i in range(2):
                player.take_damage()
            return "damage"

    def check_player_death(self):
        """
        End the game if player runs out of oxygen or dies from
        getting hit by asteroids. Reset the game if necessary
        """
        if self._player._oxygen_meter.get_current_oxygen_level() == 0 or self._player._current_health == 0:
            self.reset_game()

    def create_asteroid_hitbox(self, asteroid):
        """
        Creates a rectangular collision box for an asteroid.
        Returns the pyray.Rectangle object used for the hitbox.
        """
        asteroid_hitbox = pyray.Rectangle(
            asteroid.get_position().x - asteroid._sprite_texture.width / 2,
            asteroid.get_position().y - asteroid._sprite_texture.width / 2,
            asteroid.get_size().x,
            asteroid.get_size().y,
        )
        return asteroid_hitbox

    def create_player_hitbox(self, player=None):
        """
        Creates a rectangular collision box for an player.
        Returns the pyray.Rectangle object used for the hitbox.
        """

        if not player:
            player = self._player
        player_hitbox = pyray.Rectangle(
            player.get_position().x, player.get_position().y, player.get_size().x, player.get_size().y
        )
        return player_hitbox

    def get_player_triangle_data(self, player):
        """
        Returns the vertices of the triangular Sprites.Spaceship as a tuple.
        Tuple is used to track the vertices needed to simulate a triangle collision box.
        """
        player_hitbox = self.create_player_hitbox(player)
        v1 = pyray.Vector2(player_hitbox.x + player_hitbox.width / 2, player_hitbox.y - 8)
        v2 = pyray.Vector2(player_hitbox.x, player_hitbox.y + player_hitbox.height)
        v3 = pyray.Vector2(player_hitbox.x + player_hitbox.width, player_hitbox.y + player_hitbox.height)
        return (v1, v2, v3)

    def get_asteroid_cicle_data(self, asteroid):
        """
        Returns the center and radius of asteroid as a tuple.
        Tuple is used to track the radius and center
        needed to simulate a circular collision box.
        """
        center = pyray.Vector2(int(asteroid.get_position().x), int(asteroid.get_position().y))
        radius = asteroid.get_size().x / 2
        return (center, radius)

    def check_asteroid_player_collision(self, asteroid, player=None):
        """
        Checks if the asteroid collides with the player. Uses A
        circle hitbox detection for the asteroid with any side of the player triangular hitbox sides.
        Hit by regular asteroid: player damage.
        hit by icy asteroid: deal some damage and freeze player for a period of time.
        Hit by firey asteroid: extra player damage.
        For every hit, reset score multiplier for the player and
        remove asteroid from the asteroid list.
        """

        if not player: 
            player = self._player
        center, radius = self.get_asteroid_cicle_data(asteroid)

        # Vertices for the player hitbox triangle sides
        v1, v2, v3 = self.get_player_triangle_data(player)

        # Triangle-circle collision detection for player-asteroid hit
        if (
            pyray.check_collision_circle_line(center, radius, v1, v2)
            or pyray.check_collision_circle_line(center, radius, v1, v3)
            or pyray.check_collision_circle_line(center, radius, v2, v3)
        ):
            player.get_player_points().reset_multiplier()

            asteroid_hit_event = self.deal_player_damage(asteroid.get_texture(), player)
            self._asteroids_list.remove(asteroid)

            if asteroid_hit_event == "damage":
                self.play_damage_sfx()
            elif asteroid_hit_event == "freeze":
                player.play_freeze_sfx()

    def check_asteroid_laser_collision(self, asteroid, player=None):
        """
        Checks if any of the player's lasers collide with the asteroid.
        If so, the laser is destroyed.
        """

        if not player:
            player = self._player
        center, radius = self.get_asteroid_cicle_data(asteroid)
        for laser in player.get_lasers()[:]:
            laser_hitbox = pyray.Rectangle(laser.get_position().x, laser.get_position().y, laser.get_size().x, laser.get_size().y)
            if pyray.check_collision_circle_rec(center, radius, laser_hitbox):
                player._laser_projectiles.remove(laser)

    def check_player_powerup_collision(self, powerup, player=None):
        """
        Checks if the powerup collides with the player. Uses A
        rectangular hitbox detection for both player and powerup.
        Collected uncased O2 powerup: refuel oxygen
        Collected heart powerup: add one heart to player
        Collected ammo powerup: increase player laser ammo by 1
        """

        if not player:
            player = self._player

        # Takes a parameter since powerups vary by size
        power_up_hitbox = self.create_power_up_hitbox(powerup)

        player_hitbox = self.create_player_hitbox(player)

        if pyray.check_collision_recs(power_up_hitbox, player_hitbox):
            # O2 requires unlocking first (shoot to unlock
            event = self.increase_player_stats(powerup, player)

            if event == "oxygen_collected":
                self.play_collection_sfx("bubble.ogg")

            elif event == "ammo_collected":
                self.play_collection_sfx("ammo_collect.ogg")

            elif event == "health_collected":
                self.play_collection_sfx("heart_collect.ogg")

    def check_laser_O2_powerup_collision(self, powerup, player=None):
        """
        Checks if any of the player's lasers collide with the cased O2 Powerup.
        If so, the laser is destroyed and the O2 Powerup is unlocked for the player
        to collect the oxygen.
        """

        if not player:
            player = self._player
        # Create player hitboxes for collision detection
        power_up_hitbox = self.create_power_up_hitbox(powerup)
        for laser in player.get_lasers():
            laser_hitbox = pyray.Rectangle(laser.get_position().x, laser.get_position().y, laser.get_size().x, laser.get_size().y)

            if (
                isinstance(powerup, Sprites.O2_PowerUP)
                and powerup.get_lock_status() == True
                and pyray.check_collision_recs(power_up_hitbox, laser_hitbox)
            ):
                # So that player can now collect oxygen bubble
                powerup.change_lock_status(False)
                player._laser_projectiles.remove(laser)
                return True
        return False

    def asteroid_collision_check(self, player=None):
        """
        Handles collision detection between asteroids, player, and lasers.
        Uses circle-triangle collision for more accurate hit detection.
        Different asteroid types cause different effects on player on collision:
        - Fiery: Higher damage (3 hearts)
        - Icy: Freezes player temporarily + moderate damage
        - Normal: Standard damage (2 hearts)
        If asteroids collide with the lasers, delete the laser, NOT the asteroid.
        """

        if not player:
            player = self._player
        for asteroid in self._asteroids_list[:]:
            self.check_asteroid_player_collision(asteroid, player)
            self.check_asteroid_laser_collision(asteroid, player)

    def powerup_collision_check(self, player=None):
        """
        Manages collisions between player and power-ups, and laser interactions
        with locked O2 power-ups. Each power-up has unique collection mechanics:
        - O2: Must be unlocked by shooting first
        - Ammo: Direct collection
        - Health: Direct collection
        This causes the player to have to make strategic decisions around oxygen management.
        """

        if not player:
            player = self._player
        for powerup in self._power_ups[:]:
            self.check_player_powerup_collision(powerup, player)
            if self.check_laser_O2_powerup_collision(powerup, player):
                self.play_explosion_sfx()

    def treasure_collision_check(self, player=None):
        """
        Handles player-treasure collisions. When player
        collides with treasure, they add the treasures point value to
        their school. Different treasures have different point values, with rarer items worth more points.
        All treasures increase the score multiplier equally.
        """

        if not player:
            player = self._player
        treasure_points = {
            Assets.game_assets.get_asset_texture("iron.png"): 50,
            Assets.game_assets.get_asset_texture("diamond.png"): 200,
            Assets.game_assets.get_asset_texture("emerald.png"): 100,
            Assets.game_assets.get_asset_texture("ruby.png"): 75,
        }
        for treasure in self._treasure[:]:
            treasure_hitbox = self.create_treasure_hitbox(treasure)
            player_hitbox = self.create_player_hitbox(player)

            if pyray.check_collision_recs(treasure_hitbox, player_hitbox):
                self.increase_player_points(treasure, treasure_points, player)
                self._play_treasure_collect_sfx()

    def increase_player_stats(self, powerup, player=None):
        """
        Depending on the type of powerup upon collect, either
        increase ammo, health, or oxygen, award points and increase score multiplier.
        Remove powerup from the powerup list.
        """

        if not player:
            player = self._player
        if isinstance(powerup, Sprites.O2_PowerUP):
            if powerup.get_lock_status():
                return None

            player.get_oxygen_meter().increase_oxygen()
            event = "oxygen_collected"

        # Ammo and health can be collected directly
        elif isinstance(powerup, Sprites.Ammo_PowerUP):
            player.increase_ammo()
            event = "ammo_collected"

        elif isinstance(powerup, Sprites.HeartCapsule_PowerUP):
            player.increase_health()
            event = "health_collected"
        else:
            return None

        self.collect_item(powerup)
        player.get_player_points().increase_points(50)
        player.get_player_points().increase_multiplier(0.1)

        return event

    def create_power_up_hitbox(self, powerup):
        """
        Creates a rectangular collision box for an powerup.
        Returns the pyray.Rectangle object used for the powerup.
        """
        power_up_hitbox = pyray.Rectangle(powerup.get_position().x, powerup.get_position().y, powerup.get_size().x, powerup.get_size().y)
        return power_up_hitbox

    def create_treasure_hitbox(self, treasure):
        """
        Creates and returns a hitbox (pyray.Rectangle) for a given treasure object.
        """
        treasure_hitbox = pyray.Rectangle(
            treasure.get_position().x, treasure.get_position().y, treasure.get_size().x, treasure.get_size().y
        )
        return treasure_hitbox

    def increase_player_points(self, treasure, treasure_points, player=None):
        """
        Handles the actions when a treasure is collected, plays the collection sound.
        removes the treasure, and increases the player's points and player's score multiplier.
        """

        if not player:
            player = self._player
        self._treasure.remove(treasure)
        treasure_texture = treasure.get_texture()
        player.get_player_points().increase_points(treasure_points[treasure_texture])
        player.get_player_points().increase_multiplier(0.1)

    def initialize_collision_checks(self, player=None):
        """Runs all collision detection systems each frame."""

        if not player:
            player = self._player
        self.asteroid_collision_check(player)
        self.powerup_collision_check(player)
        self.treasure_collision_check(player)

    def update_world(self):
        """ Updates position of all game objects """
        self.initiate_asteroid_spawning_mechanics()
        self.update_asteroids()
        self.update_treasure()
        self.update_power_ups()

    def draw_world(self):
        """ Draws all game objects """
        self.draw_asteroids()
        self.draw_power_ups()
        self.draw_treasure()
        self.draw_outer_space()
        
    def initialize_game(self):
        """Main game loop content - updates all game elements each frame."""
        self.update_world()
        self.draw_world()
        self._player.initialize_player_mechanics()
        self._game_clock.run_clock()
        self._game_clock.draw_time()
        self.initialize_collision_checks()
        self.start_music()
        pyray.update_music_stream(self._game_music)

    def should_exit_menu_status(self):
        """Checks if user has clicked exit button."""
        return self._menu._exit_clicked

    def change_game_difficulty(self, location, use_mock=False):
        """
        Weather API integration that modifies game difficulty based on
        real-world weather data. Temperature affects asteroid types,
        while wind speed affects asteroid movement speed.

        Falls back to defaults if location data cannot be retrieved.

        location should be in the format of "42.1,61.2"
        """

        location_formatted = location.split(",")

        if len(location_formatted) != 2:
            self._location_custom = self._location_default
            self._game_temperature_custom = self._game_temperature_default
            self._max_speed_range_custom = self._max_speed_range_default[:]
        else:
            if use_mock:
                location_data = WeatherApiFake.get_location_lat_long_temp_wspd(location_formatted[0], location_formatted[1])
            else:
                location_data = WeatherApi.get_location_lat_long_temp_wspd(location_formatted[0], location_formatted[1])

            if "temperature" in location_data and "windspeed" in location_data:

                # Scale wind speed to appropriate game speed range
                wind_speed_range = [location_data["windspeed"] * 100 + 1, location_data["windspeed"] * 100 + 50]
                self._location_custom = location
                self._game_temperature_custom = location_data["temperature"]
                self._max_speed_range_custom = wind_speed_range
                # Store a list with the same data, but don't let them reference each other
                self._max_speed_range_default = wind_speed_range[:]


            else:
                # Fallback to defaults if API call fails
                self._location_custom = self._location_default
                self._game_temperature_custom = self._game_temperature_default
                self._max_speed_range_custom = self._max_speed_range_default[:]

    def run_optimized(self):
        """
        Main game loop that handles menu navigation, game state transitions,
        and drawing appropriate buttons based on game state.
        Uses DoublyLinkedStack data structure for better efficiency.

        """

        # Initialize with the main menu state
        self._menu._menu_state_stack.push("main_menu")

        while not pyray.window_should_close() and not self.should_exit_menu_status():
            pyray.begin_drawing()
            pyray.clear_background((0,0,0,0))

            # This current_state is used to determine what new menu to now run
            current_state = self._menu._menu_state_stack.top()

            # Menu screen to run based on current game state
            if current_state in self._screens:
                self._screens[current_state]()
            else:
                print(current_state + " not recognized.")

            pyray.end_drawing()

        # store the games data to be saved (location data, player leaderboard)
        saved_data = {"Game Leaderboard": self._menu._leaderboard, "Location": self._location_custom, "Location temperature": self._game_temperature_custom, 
                    "Location wind speed range": self._max_speed_range_custom}

        GameSaver.save_game_data_file(saved_data)

        # Close the game
        self.cleanup_asteroids_game()

    def handle_main_menu(self):
        """
        Handles the main menu logic, including drawing the menu and resetting the input box.
        """
        self._menu.run_menu()
        self._user_input_box.reset_input_box()

    def handle_death_menu(self):
        """
        Handles the death menu logic, drawing the death screen.
        """
        if self._client is None:
            self._menu.run_death_menu()
        else:
            world = self._client.world

            self._menu.run_death_menu(
                world["player_stats"],
                world["dead_players"]
            )

        if self._menu._menu_state_stack.top() == "main_menu":

            if self._is_host:
                self.stop_host_server()

            elif self._client is not None:
                self.disconnect_guest()

    def handle_leaderboard_menu(self):
        """
        Handles the leaderboard menu logic, drawing the leaderboard.
        """
        self._menu.run_leaderboard_menu()
    
    def handle_multiplayer_menu(self):
        self._menu.run_multiplayer_menu()

    def draw_lobby_players(self, dead_players=None):
        """
        Handles player movement and drawing during the lobby and gameplay.

        main thread draws the local spaceship based on keyboard input. The updated position is stored in the
        client object for the client thread to send to the server.

        The other spaceship is drawn using the most recent coordinates
        received by the client thread. This allows the main thread to
        continue drawing w/o waiting for a server response.
        """

        if not dead_players:
            dead_players = {}

        if self._player_name not in dead_players:
            direction = self._player.handle_input()

            # local movement
            self._player.move(direction)
            self._player.check_window_boundaries()
            self._player.draw_spaceship()

            # LobbyClient.run() picks this up the next time it contacts the server.
            position = self._player.get_position()
            self._client.position = (position.x, position.y)

        players = self._client.players

        self._player_count = len(players)

        for name, player in players.items():

            if name == self._player_name or name in dead_players:
                continue

            texture = self._player.get_texture()
            size = self._player.get_size()

            source_rect = pyray.Rectangle(
                0, 0,
                texture.width,
                texture.height
            )

            destination_rect = pyray.Rectangle(
                player["x"],
                player["y"],
                size.x,
                size.y
            )

            pyray.draw_texture_pro(
                texture,
                source_rect,
                destination_rect,
                pyray.Vector2(),
                0,
                raylib.ORANGE
            )

            pyray.draw_text(
                name,
                int(player["x"]),
                int(player["y"]) - 25,
                20,
                raylib.WHITE
            )

    def handle_host_game(self):
        """ Draws the host game lobby and players after server sends game state information"""
        if self._server is None:
            self.start_host_server()

        self.draw_lobby_players()

        pyray.draw_text(
            f"WAITING FOR PLAYERS ({self._player_count}/2)",
            50, 50, 30, raylib.WHITE
        )

        pyray.draw_text(
            f"HOST IP: {self._host_ip}",
            50, 100, 24, raylib.LIGHTGRAY
        )

        self._menu.run_host_game_menu(self._player_count)
        if self._menu._start_multiplayer_game_clicked:
            self._gameserver.StartGame()
            self._menu._start_multiplayer_game_clicked = False
        
        # handles terminating server when not in the host game menu
        if self._menu._menu_state_stack.top() == "multiplayer":
            self.stop_host_server()
            return

        if self._client.AllPlayersReady():
            self._menu._menu_state_stack.push("loading_screen")
            self._menu._start_timer.activate()
            return

    def start_host_server(self):
        """
        Initializes the server and creates a client for the host.

        host computer runs three threads
        main thread handles player input, game calculations and drawing.
        server thread listens for and processes incoming requests.
        client thread continuously sends and receives game state information.
        """

        self._server, self._gameserver = GameServer.StartServer()

        self._is_host = True
        self._player_name = "Host"

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            self._host_ip = s.getsockname()[0]

        position = self._player.get_position()

        self._client = PlayerClient.LobbyClient(
            "127.0.0.1",
            self._player_name,
            (position.x, position.y)
        )

        self._guest_player = Sprites.Spaceship(
            pos=pyray.Vector2()
        )


        self._client.start()

    def stop_host_server(self):
        """Stops the server and resets multiplayer variables."""

        if self._client is not None:
            self._client.running = False

        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()

        self._server = None
        self._gameserver = None
        self._client = None
        self._player_name = None
        self._host_ip = None
        self._is_host = False
        self._player_count = 0

        self._dead_players.clear()
        self._spectating = True

        self._shots_processed = {
            "Host": 0,
            "Guest": 0
        }

        self.reset_background()
        self.reset_asteroids()
        self.reset_difficulty()
        self.clear_collectibles()
        self._player.reset_player()
        self._game_clock.reset_time()
        self._guest_player = None

    def disconnect_guest(self):
        """Removes the guest from the host's server."""
        if self._client is not None:
            self._client.running = False

        self._client = None
        self._player_name = None
        self._host_ip = None
        self._player_count = 0
        self._connection_message = ""

        self._ip_input_box.reset_input_box()    

        self._player.reset_player()
        self._game_clock.reset_time()

    def join_host_server(self, host_ip):
        """"
        Attempts to connect the guest to the host's server.

        guest only runs two threads
        The main thread handles player input and drawing, while
        the client thread communicates with the host's server.
        """

        try:
            ipaddress.IPv4Address(host_ip)

        except ValueError:
            self._connection_message = "Invalid IP address"
            return

        self._player_name = "Guest"
        self._host_ip = host_ip
        self._is_host = False

        position = self._player.get_position()

        position.x = Settings.ADJUSTED_WIDTH * 0.75
        position.y = Settings.ADJUSTED_HEIGHT / 2

        self._client = PlayerClient.LobbyClient(
            host_ip,
            self._player_name,
            (position.x, position.y)
        )

        self._connection_message = "Connecting..."

        self._client.start()

    def handle_join_game(self):
        """
        Connect once the guest enters the host's IP address. While the client
        waits for a response, we can still draw the menu and check for Back.
        """

        if self._client is not None:

            if not self._is_host and self._client.error == "Disconnected":
                self.disconnect_guest()

                stack = self._menu._menu_state_stack

                while not stack.isEmpty() and stack.top() != "main_menu":
                    stack.pop()

                if stack.isEmpty():
                    stack.push("main_menu")

                return

            elif self._client.error:
                error = self._client.error
                self.disconnect_guest()
                self._connection_message = error

        if self._client is None:

            pyray.draw_text(
                "ENTER HOST IP ADDRESS",
                50, 50, 30, raylib.WHITE
            )

            self._ip_input_box.enable_input_box()

            if self._ip_input_box._enter_is_pressed:

                host_ip = self._ip_input_box._text_to_save

                self.join_host_server(host_ip)

                self._ip_input_box.reset_input_box()

            pyray.draw_text(
                self._connection_message,
                int(Settings.ADJUSTED_WIDTH / 2 - 240 * Settings.SCALE_FACTOR),
                int(330 * Settings.SCALE_FACTOR),
                24,
                raylib.RED
            )

        elif not self._client.players:

            pyray.draw_text(
                "CONNECTING...",
                50, 50, 30, raylib.WHITE
            )

        else:

            self.draw_lobby_players()

            pyray.draw_text(
                "WAITING FOR HOST TO START",
                50, 50, 30, raylib.WHITE
            )

            if self._client.AllPlayersReady():
                self._menu._menu_state_stack.push("loading_screen")
                self._menu._start_timer.activate()
                return

        self._menu.run_join_game_menu()

        if self._menu._menu_state_stack.top() == "multiplayer":
            self.disconnect_guest()

    def handle_options_menu(self):
        """
        Handles the options menu, including drawing difficulty information and handling user input for difficulty and whether to erase data.
        """
        self._menu.run_options_menu()
        self._menu.draw_difficulty_information(
            self._location_custom, str(self._game_temperature_custom), str(self._max_speed_range_custom) 
        )

        if self._menu._difficulty_clicked:
            # Only display the input box if the difficulty button hasn't been clicked
            self._user_input_box.enable_input_box()
            if self._user_input_box._enter_is_pressed:
                location_typed = self._user_input_box._text_to_save
                # Use the real weather API only if a key is configured; otherwise
                # fall back to the offline mock so the game works with no setup.
                self.change_game_difficulty(location_typed, use_mock=not WeatherApi.API_KEY_AVAILABLE)
                self._user_input_box.reset_input_box()

        # Erase save data upon button click
        if self._menu._erase_file_clicked:
            # Reset games leaderboard, and location data displays in-game as well
            self._game_temperature_custom = 55
            self._max_speed_range_custom = [200, 250]
            self._max_speed_range_default = [200, 250]
            self._location_custom = "Default"
            self._menu._leaderboard = []
            self._menu._erase_file_clicked = False

    def handle_start_game(self):
        """
        Runs each frame. In multiplayer, only the host updates the world and
        checks collisions for both ships. Both players draw the world they
        received from the server.
        """
        if self._client is None:
            self.initialize_game()
            self.check_player_death()

        else:
            if self._client.error == "Disconnected":
                self.disconnect_guest()

                stack = self._menu._menu_state_stack

                while not stack.isEmpty() and stack.top() != "main_menu":
                    stack.pop()

                if stack.isEmpty():
                    stack.push("main_menu")

                return

            if self._is_host:
                # Read the latest player information received by the client thread.
                players = self._client.players

                if "Guest" in players:
                    guest = players["Guest"]

                    # Drawing the guest at (x, y) doesn't move the ship we check for collisions.
                    position = self._guest_player.get_position()
                    position.x = guest["x"]
                    position.y = guest["y"]

                self.update_world()
                self._game_clock.run_clock()

                ships = {
                    "Host": self._player,
                    "Guest": self._guest_player
                }

                for name, ship in ships.items():

                   if name in players and name not in self._dead_players:

                        shots = players[name].get("shots", 0)

                        # If the count went from 2 to 4 between updates, we have two shots to check.
                        while self._shots_processed[name] < shots:
                            ship.shoot_laser()
                            self._shots_processed[name] += 1
                        
                        ship.update_lasers()
                        ship.update_frozen_status()
                        ship.drain_spaceship_oxygen()
                        self.initialize_collision_checks(ship)

                        if name not in self._dead_players:

                            if ship.get_current_health() <= 0 or ship.get_oxygen_meter().get_current_oxygen_level() <= 0:

                                self._dead_players[name] = self._game_clock.get_current_time()
                                ship.get_lasers().clear()

                player_stats = {}

                for name, ship in ships.items():

                    player_stats[name] = {
                        "health": ship.get_current_health(),
                        "ammo": ship.get_current_ammo(),
                        "oxygen": ship.get_oxygen_meter().get_current_oxygen_level(),
                        "score": ship.get_player_points().get_current_points(),
                        "multiplier": ship.get_player_points().get_multiplier(),
                        "frozen": ship._is_frozen
                    }


                # texture info not needed
                asteroids = []

                for asteroid in self._asteroids_list:

                    position = asteroid.get_position()

                    asteroids.append({
                        "x": position.x,
                        "y": position.y,
                        "rotation": asteroid.get_rotation(),
                        "type": asteroid.asteroid_type
                    })
                
                treasure = []

                for item in self._treasure:

                    position = item.get_position()

                    treasure.append({
                        "x": position.x,
                        "y": position.y,
                        "texture": item.texture_name
                    })

                powerups = []

                for item in self._power_ups:

                    position = item.get_position()

                    powerups.append({
                        "x": position.x,
                        "y": position.y,
                        "type": item.powerup_type,
                        "locked": item.get_lock_status() if item.powerup_type == "O2" else False
                    })

                lasers = []

                for name, ship in ships.items():

                    for laser in ship.get_lasers():

                        position = laser.get_position()

                        lasers.append({
                            "x": position.x,
                            "y": position.y,
                            "owner": name
                        })
                # A guest who disconnected may never have died. Only check players still here.
                game_over = True

                for name in players:
                    if name not in self._dead_players:
                        game_over = False
                        break

                # store world objects calculated by the host's main thread.
                # The server returns this information to both clients
                # whenever they call UpdateServerState()

                self._gameserver.world = {
                    "asteroids": asteroids,
                    "treasure": treasure,
                    "powerups": powerups,
                    "game_time": self._game_clock.get_current_time(),
                    "player_stats": player_stats,
                    "lasers": lasers,
                    "dead_players": self._dead_players.copy(),
                    "game_over": game_over
                }

            if self._client.world.get("game_over", False):
                self.set_to_death_screen()
                return

            # Even if the host stops watching, the guest still needs the world updated above.
            if self._is_host and not self._spectating:
                pyray.draw_text(
                    "Spectating...",
                    100, 300, 30, pyray.WHITE
                )
                return
            
            
            # Both computers draw the latest world received by their
            # respective client threads
            world = self._client.world

            if not world:
                return
            
            player_stats = world["player_stats"]
            
            if not self._is_host:
                self._game_clock._current_time = world["game_time"]

                if player_stats["Guest"]["frozen"]:
                    self._player.freeze_player()
                else:
                    self._player.unfreeze_player()



            asteroid_textures = {
                "normal": "meteor.png",
                "icy": "icy_meteor.png",
                "fiery": "fiery_meteor.png"
            }

            for data in world["asteroids"]:

                asteroid = Sprites.Asteroid(
                    pyray.Vector2(data["x"], data["y"]),
                    0,
                    pyray.Vector2()
                )

                texture_name = asteroid_textures[data["type"]]

                asteroid.set_texture(
                    Assets.game_assets.get_asset_texture(texture_name)
                )

                asteroid._rotation = data["rotation"]

                asteroid.draw_asteroid()
                            
            for data in world["treasure"]:

                item = Sprites.Treasure(
                    pyray.Vector2(data["x"], data["y"]),
                    0,
                    pyray.Vector2()
                )

                item.set_texture(
                    Assets.game_assets.get_asset_texture(data["texture"])
                )

                item.draw_sprite(0, pyray.Vector2(), pyray.WHITE)

            powerup_types = {
                "O2": Sprites.O2_PowerUP,
                "Ammo": Sprites.Ammo_PowerUP,
                "HP": Sprites.HeartCapsule_PowerUP
            }

            for data in world["powerups"]:

                powerup = powerup_types[data["type"]](
                    pyray.Vector2(data["x"], data["y"]),
                    0,
                    pyray.Vector2()
                )

                if data["type"] == "O2":
                    powerup.change_lock_status(data["locked"])

                powerup.draw_sprite(0, pyray.Vector2(), pyray.WHITE)

            for data in world["lasers"]:

                laser = Sprites.Laser(
                    pyray.Vector2(data["x"], data["y"])
                )

                laser.draw_sprite(0, pyray.Vector2(), pyray.WHITE)

            self.draw_outer_space()
            dead_players = world["dead_players"]

            self.draw_lobby_players(dead_players)

            if self._player_name not in dead_players:

                if self._player.handle_shooting_input():
                    self._client.shots += 1

            else:
                if self._menu.leave_game_button_handling():

                    if self._is_host:
                        self._spectating = False

                    else:
                        self.disconnect_guest()

                        stack = self._menu._menu_state_stack

                        while not stack.isEmpty() and stack.top() != "main_menu":
                            stack.pop()

                        if stack.isEmpty():
                            stack.push("main_menu")

                    return

                

            self._game_clock.draw_time()
            stats = player_stats[self._player_name]

            self._player.display_hp(stats["health"])
            self._player.display_ammo(stats["ammo"])
            self._player.get_oxygen_meter().draw_oxygen_level(stats["oxygen"])
            self._player.get_player_points().draw_points(stats["score"])
            self._player.get_player_points().draw_multiplier(stats["multiplier"])

    def handle_loading_screen(self):
        """
        Displays loading screen while game resources initialize.
        Repeatedly updates start_timer in the mean time.
        """
        loading_texture = Assets.game_assets.get_asset_texture("loading_screen.png")
        loading_texture_source = pyray.Rectangle(0, 0, loading_texture.width, loading_texture.height)
        loading_texture_dest = pyray.Rectangle(0, 0, Settings.ADJUSTED_WIDTH, Settings.ADJUSTED_HEIGHT)
        pyray.draw_texture_pro(loading_texture, loading_texture_source, loading_texture_dest, pyray.Vector2(), 0, raylib.WHITE)
        self._menu._start_timer.update()

    def cleanup_asteroids_game(self):
        """
        Performs cleanup when the game loop ends:
        unload assets and close the window.
        """

        if self._is_host:
            self.stop_host_server()

        elif self._client is not None:
            self.disconnect_guest()

        Assets.game_assets.unload()
        pyray.close_audio_device()
        pyray.close_window()


if __name__ == "__main__":
    game_test = SpaceGame()
    game_test.run_optimized()
