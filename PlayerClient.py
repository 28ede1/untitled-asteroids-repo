import threading
import xmlrpc.client
import time

class LobbyTransport(xmlrpc.client.Transport):
    """
    Creates or retrieves an HTTP connection and sets
    its socket timeout to 5 seconds.
    """

    def make_connection(self, host):
        connection = super().make_connection(host)

        # The timeout limits how long client waits for network operation. ie. 
        # guest sending request and host suddenly closing game. After x seconds, python is told to raise a timeout error
        connection.timeout = 5.0
        return connection


class LobbyClient:
    """
    Threaded Client object for communicating player information to server and receiving game world information from server
    """

    def __init__(self, ip, name, position):

        self.ip = ip
        self.in_game_name = name
        self.position = position

        # stores all connected players information 
        self.players = {}

        # stores all game objects the server calculates
        self.world = {}
        # stores count of all lasers that player has shot 
        self.shots = 0

        self.error = ""

        # whether client should still communicate with the server
        self.running = True

        self.game_started = False


    def start(self):
        """Runs the client-server connection processing on a separate thread."""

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
        Handles the initial ocnnection with the server, and the processing and sending of player and 
        game world updates between client and server.
        """
        joined = False

        try:
            client = xmlrpc.client.ServerProxy(
                f"http://{self.ip}:8888",
                transport=LobbyTransport()
            )

            # This information stores the player information that the local player has sent for server processing.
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

                # Acknowledgement system; passing self.start_requested back into the UpdateServerState 
                # lets the client tell the host that the client has acknowledged the start request
                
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