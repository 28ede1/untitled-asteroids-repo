import threading
import xmlrpc.client
import time

class LobbyTransport(xmlrpc.client.Transport):
    """
    Give the client a 5 second timeout when communicating with the host.
    """

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = 5.0
        return connection


class LobbyClient:
    """
    Both the host and guest run a LobbyClient for their own ship.
    """

    def __init__(self, ip, name, position):

        self.ip = ip
        self.in_game_name = name
        self.position = position

        self.players = {}
        self.error = ""
        self.running = True

        self.game_started = False

        self.world = {}

        self.shots = 0

    def start(self):
        """Run the client on a separate thread so waiting on the server doesn't slow down movement."""

        # daemon=True lets Python exit even if we're still waiting on the server.

        client_thread = threading.Thread(
            target=self.run,
            daemon=True
        )

        client_thread.start()

    def AllPlayersReady(self):
        """
        Checks whether both players have acknowledged
        the server's start request.
        """

        if len(self.players) != 2:
            return False

        for player in self.players.values():
            if not player["ready"]:
                return False

        return True

    def run(self):
        """
        Join once, then keep sending updates through the lobby and the game.
        Game.py reads the most recent players and world each time it draws.
        """
        joined = False

        try:
            client = xmlrpc.client.ServerProxy(
                f"http://{self.ip}:8888",
                transport=LobbyTransport()
            )

            x, y = self.position

            player = {
                "x": x,
                "y": y,
                "ready": False
            }

            joined = client.gameserver.AddPlayer(
                self.in_game_name, player
            )

            if not joined:
                self.error = "Lobby full"
                return

            while self.running:

                x, y = self.position

                # Once the host clicks Start, we get True back in game_started.
                # On the next call we send it back as ready. AllPlayersReady()
                # checks that both players have done this before loading the game.
                self.players, self.game_started, self.world = client.gameserver.UpdateServerState(
                    self.in_game_name, x, y, self.game_started, self.shots
                )

                # Pause between requests. This only slows down the client thread.
                time.sleep(1 / 30)

            # meant to remove player once they exit (or click 'back')
            client.gameserver.RemovePlayer(self.in_game_name)

        except (OSError, xmlrpc.client.Error):
            
            if joined:
                self.error = "Disconnected"
            else:
                self.error = "Could not connect to host"