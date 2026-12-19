import threading
import xmlrpc.client
import time

class LobbyTransport(xmlrpc.client.Transport):
    """
    Configures the client's HTTP connection to have a 1 second timeout
    during communication. 
    """

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = 5.0
        return connection


class LobbyClient:
    """
    Connects to the server, registers the player,
    continously sends and receives player's coordinates from the server 
    gamestate, and removes disconnected players from the game state.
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
        """
        Starts wkth a separate thread for client-server communication so network requests
        don't block the game loop.
        """

        # Creates a background thread to handle client-server sharing
        # of game state information. daemon-true allows the python program
        # to close even if the thread is still running.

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
        Attepts to connect with the server and 
        join the lobby (send player information to the server).
        Then, continuously sends and receives game state info between the 
        client and the server.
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

                self.players, self.game_started, self.world = client.gameserver.UpdateServerState(
                    self.in_game_name, x, y, self.game_started, self.shots
                )

                # rate limits the thread to prevent too many requests from being sent in a short time.
                time.sleep(1 / 30)

            # meant to remove player once they exit (or click 'back')
            client.gameserver.RemovePlayer(self.in_game_name)

        except (OSError, xmlrpc.client.Error):
            
            # player connected by lost connection
            if joined:
                self.error = "Disconnected"
            # never successfully connected
            else:
                self.error = "Could not connect to host"