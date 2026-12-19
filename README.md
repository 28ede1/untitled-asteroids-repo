# An Untitled Asteroids Game

Play solo or with a second player on your local network. Dodge falling asteroids, collect treasure and shoot open oxygen tanks to stay alive as long as possible.

*Built from scratch in Python with raylib. Highlights: a custom doubly-linked-stack menu system, weather-API-driven dynamic difficulty (with an offline fallback), and JSON save/load with a persistent top-5 leaderboard.*

## Demo

[![Watch the gameplay demo](https://img.youtube.com/vi/HkXz9sZ7LCc/maxresdefault.jpg)](https://youtu.be/HkXz9sZ7LCc)

*(click for a full gameplay video)*

![Gameplay screenshot](https://github.com/user-attachments/assets/81c6e9b8-80dc-4d3a-8df3-12543938e3e9)

## Quick Start

Requires Python 3.14. No account or API key needed.

```bash
git clone https://github.com/28ede1/untitled-asteroids-repo.git
cd untitled-asteroids-repo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python Game.py
```

### Optional: live weather difficulty

The Difficulty option can pull real-world temperature and wind speed for a location you enter. Without a key, it automatically uses built-in offline data, so the game is fully playable with no setup.

To enable live weather:
  1. Get a free RapidAPI key for the [Weatherbit API](https://rapidapi.com/weatherbit/api/weather).
  2. Create a `.env` file in the project root containing: `WEATHER_API_KEY=your_api_key`

## Controls

  * **Move** — Arrow Keys
  * **Shoot** — Spacebar

## Multiplayer

Run the game on both computers and select **Multiplayer** from the main menu.

1. On one computer, click **Host Game**. The host's IP address appears right under the player count.
2. On the other computer, click **Join Game**, type in that IP address and press **Enter**.
3. Once the lobby shows **2/2**, the host can click **Start**.

Both players can move around in the lobby. If you're testing with two copies of the game on the same computer, enter `127.0.0.1` to join. The game uses port `8888`.

You each have your own health, ammo, oxygen and score. The items on screen are shared. For example, you can shoot open an oxygen tank and the other player can collect the bubble.

If you die first, you can keep watching or click **Leave Game**. If you're hosting, keep the game open until the other player finishes. Your computer is still running the game for them. The results screen shows each player's score and time survived.

## Core Gameplay

#### Asteroids
Asteroids spawn randomly from the top of the screen and fall to the bottom of the screen at different times. Asteroids come in three types: Normal (Deals regular damage to the player upon collision), Icy (Deals less damage but freezes the player for a brief period), Fiery (Deals more damage to the player).

#### Player, Powerups

While avoiding asteroids, the player can collect various items; Treasure increases the player's score, Ammo refills the player's ammo capacity, Health packs restore player health, and Oxygen tanks can be shot to collect the resulting oxygen bubble to. Player oxygen drains over time and the player must manage ammo to collect enough oxygen bubbles to survive. The player's score multiplier also increases as they collect treasures and power-ups while avoiding asteroid collisions. However, the multiplier resets if the player is hit by an asteroid.

#### Difficulty Progression

The game features a dynamic difficulty system that adjusts based on the player’s survival time: 

Asteroid Frequency: Initially, asteroids spawn at regular intervals. As the player survives, the number of asteroids increases.

Asteroid Speed: Over time, the speed range of asteroids increases in a set number of intervals, making it increasingly harder to avoid asteroids.

The user can go into options and change the difficulty by typing a location in latitude,longitude format. The locations temperature is used to determine
the types of asteroids that spawn, and the wind speed is used to determine the starting speed range of the asteroids.

#### Weather API Usage

A weather API collects temperature and wind speed information for a latitude, longitude location entered by the player through the Difficulty button in the options menu. The temperature is used to modify the distribution of asteroid types, simulating weather-impact on asteroid spawning. The wind speed influences the default speed at which asteroids spawn.

#### Weather API (offline mock)

`WeatherApiFake.py` retrieves location temperature and wind speed from latitude/longitude parameters using built-in data, mirroring the main WeatherAPI method. It lets difficulty selection work with no key or network, and is used automatically when no API key is configured.

#### Save/Load Feature

The game includes a save/load feature that allows players to save their difficulty settings (temperature and wind speed) based on location provided, in addition to saving leaderboard data. The player can also click a button in settings to reset data to a fresh save file.

#### Leaderboard

In single-player, the player’s time survived and points are recorded in a leaderboard, which tracks the top 5 scores.

## More Screenshots

![Screenshot](https://github.com/user-attachments/assets/0e654e30-d04c-42c6-be5e-627beb832cf3)
![Screenshot](https://github.com/user-attachments/assets/b6ba0ef1-a3fa-4aff-9524-1819eda80059)
![Screenshot](https://github.com/user-attachments/assets/1cf8714f-59b4-48a7-bbb5-30f066ed14e5)

## Project Structure
The codebase is organized into several modules:

  * `Game.py` — main game mechanics, difficulty, and menu-screen navigation
  * `GameServer.py` — XML-RPC server that keeps track of connected players and the latest game world
  * `PlayerClient.py` — sends your position and shots to the server and receives updates while you play
  * `Sprites.py` — classes for game entities
  * `WeatherApi.py` — API calls for real weather data
  * `WeatherApiFake.py` — offline mock of `WeatherApi.py` for location weather data
  * `MyTimer.py` — timers used for various game/player mechanics
  * `Assets.py` — loading of textures, sound, and music
  * `Settings.py` — constants shared across the other modules
  * `GameSaver.py` — saving, loading, and erasing of player data
  * `GameMenu.py` — content displayed for each menu screen
  * `DoublyLinkedStack.py` — data structure used for menu traversal
  * `GameInputBox.py` — text input box used for location selection and joining a game

  * `audio`, `font`, and `images` folders store audio files, fonts, and image files respectively
  * `SavedGameData` folder holds the `player_data` file used to persist saved player information

### How multiplayer works

To follow a player moving across the screen, start with `draw_lobby_players()` in `Game.py`. It moves your ship as soon as you press an arrow key and saves the new position in `self._client.position`.

`LobbyClient.run()` sends that position to `UpdateServerState()` on a separate thread. That way you can keep moving while you wait for the server to respond. The other computer gets your position the next time it asks for an update.

The host runs a client too. The extra work happens in `handle_start_game()` in `Game.py`. Only the host spawns objects and checks collisions for both ships. It saves the results in `self._gameserver.world`, which the server sends back to both clients.

## Credits

<details>
<summary>Sprite and audio asset credits</summary>

Sprite Assets:

  * Hearts and Health Bar by VampireGirl, itch.io https://fliflifly.itch.io/hearts-and-health-bar (Creative Commons 0)

  * Space Shooter Redux by Kenny, https://www.kenney.nl/assets/space-shooter-redux (Creative Commons 0)

  * Water Cannon VFX by anton_chi, https://anton-chi.itch.io/water-cannon (Free for Personal and Commercial Use, no redistribution)

  * Treasure+ by SchiGho, https://ninjikin.itch.io/treasure, (Creative Commons BY 4.0)

  * 8-Bit Screen By Tisã, https://samplefocus.com/samples/8-bit-scream (Standard License, Royalty Free)

  * Spacebar, https://www.pixilart.com/art/spacebar-55abfeff259a667

  * The King's Heart (loop) by Free Game Music 1, https://soundcloud.com/rmaren/movement-while-my-heart-still, (Creative Commons License)

  * Pixabay Content License (https://pixabay.com/service/license-summary/):

  * Retro Coin 4 by nettimato, https://pixabay.com/sound-effects/retro-coin-4-236671/

  * Coin Received by RibhavAgrawal, https://pixabay.com/sound-effects/coin-recieved-230517/

  * Sci-Fi Bubble Pop by paespedro, https://pixabay.com/sound-effects/sci-fi-bubble-pop-89059/

  * Mag In by nettimato, https://pixabay.com/sound-effects/mag-in-82094/

  * Lighter Click by Alex_Jauk, https://pixabay.com/sound-effects/lighter-click-271118/

  * Menu Button by Leszek_Szary,  https://pixabay.com/sound-effects/menu-button-88360/

  * Breaking Glass by wjl, https://pixabay.com/sound-effects/breaking-glass-84819/

</details>