from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler
import threading
import time

class AnyPathHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ()


class GameServer:
    """
    Keeps track of both players and the latest world the host sent over.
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
        Register the host or guest. Check for a lost connection first so
        a guest who closed the game doesn't keep the lobby full.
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
        Update one player's position, ready status and shot count.
        gamestate holds what each player sent in. world holds what the host
        calculated from it (health, scores, asteroids, lasers, etc.).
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
        """Remove the guest if we haven't heard from them in over 5 seconds."""
        if "Guest" in self.gamestate:

            if time.monotonic() - self.last_guest_update_time > 5:
                self.RemovePlayer("Guest")


def StartServer():
    """
    serve_forever() waits for requests, so we run it on a separate thread.
    Game.py uses server to shut it down and gameserver to update the world.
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