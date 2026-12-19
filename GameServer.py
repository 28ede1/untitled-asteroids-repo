from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler
import threading
import time

class AnyPathHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ()


class GameServer:
    """
    Maintains the shared game state and provides methods that
    clients can call remotely to register players, synchronize
    positions, and communicate readiness to begin multiplayer gameplay.
"""
    def __init__(self):
        self.gamestate = {}
        self.max_players = 2

        # stores the last time the server heard from the guest
        # used for determining when a guest client disconnected unexpectedly
        self.last_guest_update_time = 0

        # Indicates whether the host has requested that gameplay begin.
        self.start_requested = False


        # Stores the latest world information calculated by the host.
        self.world = {}


    def AddPlayer(self, name, player):
        """
        Adds a guest client to be tracked by the server. 
        Since only two players are expected to share the same,
        the server first removes clients who have been unresponsive for a few 
        seconds, before adding a new player.
        """

        self.expire_guest()

        if name in self.gamestate:
            return False

        if len(self.gamestate) >= self.max_players:
            return False

        if name == "Guest":
            self.last_guest_update_time = time.monotonic()

        self.gamestate[name] = player

        return True

    def RemovePlayer(self, name):
        """
        Removes a player from being tracked in the gamestate.
        """
        if name in self.gamestate:
            self.gamestate.pop(name)

            self.start_requested = False

            for player in self.gamestate.values():
                player["ready"] = False

            return True
            
        return False

    def UpdateServerState(self, name, xcord, ycord, ready=False, shots=0):
        """
        Receives and stores a client's latest coordinates and acknowledgment
        of the server's start signal.

        Returns the updated game state and the server's start signal
        so clients can synchronize player positions and determine
        whether the host has requested to begin gameplay.
        """
        self.expire_guest()

        if name == "Guest":
            self.last_guest_update_time = time.monotonic()

        self.gamestate[name]["x"] = xcord
        self.gamestate[name]["y"] = ycord
        self.gamestate[name]["ready"] = ready
        self.gamestate[name]["shots"] = shots


        return self.gamestate, self.start_requested,  self.world

    def GetGameState(self):
        return self.gamestate

    def GetPlayerCount(self):
        return len(self.gamestate)

    def GetGameStatus(self):
        return self.start_requested

    def StartGame(self):

        if len(self.gamestate) == self.max_players:
            self.start_requested = True
            return True

        return False
    
    def expire_guest(self): 
        """
        Essentially disconnects connected clients who have not sent responses
        for more than 5 seconds.
        """
        if "Guest" in self.gamestate:

            if time.monotonic() - self.last_guest_update_time > 5:
                self.RemovePlayer("Guest")


def StartServer():
    """
    Initializes both a xml-rpc server object and a server threads object.
    The use of threading allows the game to handle incoming requests while still 
    concurrently processing game elements.
    """
    server = SimpleXMLRPCServer(("", 8888), requestHandler=AnyPathHandler, logRequests=False)

    gameserver = GameServer()

    server.register_function(gameserver.AddPlayer, "gameserver.AddPlayer")
    server.register_function(gameserver.RemovePlayer, "gameserver.RemovePlayer")
    server.register_function(gameserver.UpdateServerState, "gameserver.UpdateServerState")
    server.register_function(gameserver.GetGameState, "gameserver.GetGameState")
    server.register_function(gameserver.GetPlayerCount, "gameserver.GetPlayerCount")
    server.register_function(gameserver.GetGameStatus, "gameserver.GetGameStatus")

    # daemon=True allows python to automatically terminate the server thread when game closes.
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)

    server_thread.start()

    print("Server starting on port 8888")

    return server, gameserver